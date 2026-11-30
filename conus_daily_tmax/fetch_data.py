"""Retrieve native-resolution public data for the four-panel comparison."""
from pathlib import Path
import csv
import gzip
import json
import hashlib
from datetime import datetime
import numpy as np
import pandas as pd
import xarray as xr
import requests
from pyproj import CRS, Transformer
from cartopy.io import shapereader
from netCDF4 import Dataset

HERE = Path(__file__).resolve().parent
DATA = HERE / 'source_data'
DATA.mkdir(exist_ok=True)
DATE = '2012-07-15'
URLS = {
    'daymet': 'https://tds.gdex.ucar.edu/thredds/dodsC/files/d682806/daymet_v4_daily_na_tmax_2012.nc',
    'gridmet': 'https://www.reacchpna.org/thredds/dodsC/MET/tmmx/tmmx_2012.nc',
    'narr': 'https://psl.noaa.gov/thredds/dodsC/Datasets/NARR/monolevel/air.2m.2012.nc',
    'ghcn': 'https://www.ncei.noaa.gov/pub/data/ghcn/daily/by_year/2012.csv.gz',
}

def compress_netcdf(path):
    """Losslessly compress a cache and verify every stored variable byte-for-byte."""
    path = Path(path)
    compressed = path.with_suffix('.compressed.nc')
    original_bytes = path.stat().st_size
    with Dataset(path) as source, Dataset(compressed, 'w', format='NETCDF4') as target:
        target.setncatts({k:source.getncattr(k) for k in source.ncattrs() if k != '_NCProperties'})
        for name, dimension in source.dimensions.items():
            target.createDimension(name, None if dimension.isunlimited() else len(dimension))
        for name, variable in source.variables.items():
            attrs = {k:variable.getncattr(k) for k in variable.ncattrs()}
            options = {'zlib':True,'complevel':4,'shuffle':True} if variable.ndim else {}
            if '_FillValue' in attrs: options['fill_value'] = attrs.pop('_FillValue')
            output = target.createVariable(name,variable.datatype,variable.dimensions,**options)
            output.setncatts(attrs)
            variable.set_auto_maskandscale(False)
            output.set_auto_maskandscale(False)
            output[...] = variable[...]
    checks = {}
    with Dataset(path) as source, Dataset(compressed) as target:
        assert source.dimensions.keys() == target.dimensions.keys()
        assert source.variables.keys() == target.variables.keys()
        for name in source.variables:
            a,b = source[name],target[name]
            a.set_auto_maskandscale(False)
            b.set_auto_maskandscale(False)
            assert a.dtype == b.dtype and a.shape == b.shape
            original_hash = hashlib.sha256(np.asarray(a[...]).tobytes()).hexdigest()
            compressed_hash = hashlib.sha256(np.asarray(b[...]).tobytes()).hexdigest()
            assert original_hash == compressed_hash, f'Compression changed {name}'
            checks[name] = original_hash
    compressed.replace(path)
    return {'original_bytes':original_bytes,'compressed_bytes':path.stat().st_size,'raw_variable_sha256':checks}

def fetch_grids():
    for name in ['daymet', 'gridmet', 'narr']:
        dest = DATA / f'{name}_{DATE}.nc'
        if dest.exists():
            print('Cached', dest.name, flush=True)
            continue
        print('Opening', name, flush=True)
        ds = xr.open_dataset(URLS[name], engine='netcdf4')
        if name == 'daymet':
            print('Daymet projection:', ds.lambert_conformal_conic.attrs, flush=True)
            crs = CRS.from_cf(ds.lambert_conformal_conic.attrs)
            fwd = Transformer.from_crs(4326, crs, always_xy=True)
            # Densify all four edges before finding the native-grid rectangle.
            lons = np.r_[np.linspace(-125.5,-66,300), np.linspace(-125.5,-66,300), np.full(300,-125.5),np.full(300,-66)]
            lats = np.r_[np.full(300,24),np.full(300,50),np.linspace(24,50,300),np.linspace(24,50,300)]
            xx, yy = fwd.transform(lons,lats)
            factor = 1000 if ds.x.attrs.get('units') == 'km' else 1
            ix = np.flatnonzero((ds.x.values*factor >= min(xx)-2000)&(ds.x.values*factor <= max(xx)+2000))
            iy = np.flatnonzero((ds.y.values*factor >= min(yy)-2000)&(ds.y.values*factor <= max(yy)+2000))
            # Select Tmax and projection, retaining its associated coordinates.
            out = ds[['tmax','lambert_conformal_conic']].sel(time=DATE).isel(x=slice(ix.min(),ix.max()+1),y=slice(iy.min(),iy.max()+1)).load()
        elif name == 'gridmet':
            out = ds.sel(day=DATE).load()
        else:
            out = ds.sel(time=slice(DATE+'T00:00:00',DATE+'T21:00:00')).load()
            assert out.sizes['time'] == 8
        out.attrs['retrieved_from'] = URLS[name]
        out.attrs.pop('_NCProperties', None)
        # NOAA declares two distinct missing sentinels. Values are already decoded
        # to NaN; retain one unambiguous fill value when caching the subset.
        for variable in out.variables:
            out[variable].encoding.pop('missing_value', None)
        temporary = dest.with_suffix('.partial.nc')
        out.to_netcdf(temporary)
        compress_netcdf(temporary)
        temporary.replace(dest)
        print('Saved', dest.name, dict(out.sizes), flush=True)
        ds.close()

def fetch_stations():
    dest = DATA / f'ghcn_{DATE}.csv'
    if dest.exists() and dest.stat().st_size > 1000:
        return
    meta = {}
    metadata = DATA/'ghcnd-stations.txt'
    if not metadata.exists():
        response = requests.get('https://www.ncei.noaa.gov/pub/data/ghcn/daily/ghcnd-stations.txt', timeout=90)
        response.raise_for_status()
        metadata.write_text(response.text)
    for line in metadata.read_text().splitlines():
        sid = line[:11]
        lat, lon = float(line[12:20]), float(line[21:30])
        if sid.startswith('US') and -125.5 < lon < -66 and 24 < lat < 50 and line[38:40] not in ['AK','HI']:
            meta[sid] = {'station':sid,'latitude':lat,'longitude':lon,'state':line[38:40],'name':line[41:71].strip()}
    annual = Path('/tmp/ghcn-2012.csv.gz')
    if not annual.exists():
        with requests.get(URLS['ghcn'], stream=True, timeout=180) as response:
            response.raise_for_status()
            with annual.open('wb') as f:
                for chunk in response.iter_content(1024*1024): f.write(chunk)
    rows = []
    with gzip.open(annual,'rt') as f:
        for line in f:
            # Filter text before CSV parsing (the source is an annual global file).
            if ',20120715,TMAX,' not in line: continue
            fields = next(csv.reader([line]))
            sid, day, element, value, mflag, qflag, sflag = fields[:7]
            if sid in meta and not qflag.strip() and int(value) != -9999:
                rows.append({**meta[sid], 'date': DATE, 'tmax_c':int(value)/10, 'measurement_flag':mflag,'quality_flag':qflag,'source_flag':sflag,'observation_time':fields[7] if len(fields)>7 else ''})
    frame = pd.DataFrame(rows).sort_values('station')
    assert len(frame)>1000 and frame.station.is_unique
    frame.to_csv(dest,index=False)
    print('Valid station Tmax reports:',len(frame),flush=True)

def fetch_boundaries():
    # Keep downloadable cartographic resources beside the data for reproducibility.
    import cartopy
    cartopy.config['data_dir'] = DATA / 'cartopy'
    for name in ['admin_0_countries','admin_1_states_provinces_lines']:
        shapereader.natural_earth('50m','cultural',name)
    shapereader.natural_earth('50m','physical','lakes')

if __name__ == '__main__':
    fetch_grids()
    fetch_stations()
    fetch_boundaries()
    manifest = {'date':DATE,'retrieved_utc':datetime.utcnow().isoformat()+'Z','sources':URLS,
                'narr_statistic':'Maximum of eight 3-hourly 2-m air temperatures, 00–21 UTC; not continuous daily Tmax.',
                'noaa_filter':'US CONUS stations with nonmissing TMAX and blank NOAA quality flag on the selected date.',
                'buffers':'10-km geodesic radius on WGS84; illustrative proximity, not station representativeness.',
                'files':{p.relative_to(DATA).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(DATA.rglob('*')) if p.is_file()}}
    (HERE/'provenance.json').write_text(json.dumps(manifest,indent=2))

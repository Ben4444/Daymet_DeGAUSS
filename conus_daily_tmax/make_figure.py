"""Plot native cells without spatial interpolation in the Daymet map projection."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import xarray as xr
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.collections import PolyCollection, LineCollection
from matplotlib.path import Path as MPath
from matplotlib.patches import PathPatch, Rectangle, ConnectionPatch
from matplotlib.lines import Line2D
from pyproj import CRS, Transformer, Geod
from shapely.geometry import box, Point
from shapely.ops import transform, unary_union
from shapely.geometry.polygon import orient
from shapely import contains_xy
import cartopy
from cartopy.io import shapereader

HERE = Path(__file__).resolve().parent
DATA = HERE/'source_data'
cartopy.config['data_dir'] = DATA/'cartopy'
DATE = '2012-07-15'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42,'svg.fonttype':'none'})

def parts(geom):
    return list(geom.geoms) if hasattr(geom,'geoms') else [geom]

def geometry_path(geom):
    vertices, codes = [], []
    for poly in parts(geom):
        if poly.geom_type != 'Polygon': continue
        poly = orient(poly,sign=1)
        for ring in [poly.exterior,*poly.interiors]:
            coords = np.asarray(ring.coords)
            vertices.extend(coords)
            codes.extend([MPath.MOVETO]+[MPath.LINETO]*(len(coords)-2)+[MPath.CLOSEPOLY])
    return MPath(vertices,codes)

def edges(v):
    v=np.asarray(v)
    return np.r_[v[0]-(v[1]-v[0])/2,(v[:-1]+v[1:])/2,v[-1]+(v[-1]-v[-2])/2]

def main():
    daymet=xr.open_dataset(DATA/f'daymet_{DATE}.nc').squeeze(drop=False)
    gridmet=xr.open_dataset(DATA/f'gridmet_{DATE}.nc')
    narr=xr.open_dataset(DATA/f'narr_{DATE}.nc')
    stations=pd.read_csv(DATA/f'ghcn_{DATE}.csv',keep_default_na=False)
    crs=CRS.from_cf(daymet.lambert_conformal_conic.attrs)
    forward=Transformer.from_crs(4326,crs,always_xy=True)
    country_records=shapereader.Reader(shapereader.natural_earth('50m','cultural','admin_0_countries')).records()
    us=next(r.geometry for r in country_records if r.attributes['ADM0_A3']=='USA')
    conus=us.intersection(box(-125.5,24,-66,50))
    country=transform(forward.transform,conus)
    country_path=geometry_path(country)
    xmin,ymin,xmax,ymax=country.bounds
    limits=(xmin-100000,xmax+100000,ymin-100000,ymax+110000)
    # State boundary lines are transformed, rather than the data being resampled.
    state_lines=[]
    for r in shapereader.Reader(shapereader.natural_earth('50m','cultural','admin_1_states_provinces_lines')).records():
        if r.attributes.get('ADM0_A3')=='USA':
            g=r.geometry.intersection(box(-125.5,24,-66,50))
            for ln in parts(transform(forward.transform,g)):
                if ln.geom_type=='LineString' and not ln.is_empty: state_lines.append(np.asarray(ln.coords))
    lakes=[]
    for r in shapereader.Reader(shapereader.natural_earth('50m','physical','lakes')).records():
        if r.geometry.intersects(conus):
            lakes.append(transform(forward.transform,r.geometry))
    # The NARR grid uses the NCEP sphere; check coordinates against supplied lat/lon.
    narr_attrs=dict(narr.Lambert_Conformal.attrs)
    narr_attrs['earth_radius']=6371200.0
    narr_crs=CRS.from_cf(narr_attrs)
    n_to_geo=Transformer.from_crs(narr_crs,4326,always_xy=True)
    nx,ny=np.meshgrid(narr.x.values,narr.y.values)
    nlons,nlats=n_to_geo.transform(nx,ny)
    lon_error=np.abs((nlons-narr.lon.values+180)%360-180)
    lat_error=np.abs(nlats-narr.lat.values)
    _,_,coordinate_error=Geod(ellps='WGS84').inv(nlons,nlats,narr.lon.values,narr.lat.values)
    # Archive x/y coordinates are rounded; residuals are <1% of a 32 km cell.
    assert coordinate_error.max()<300, 'NARR native projection does not match coordinate arrays'
    narr_fwd=Transformer.from_crs(narr_crs,crs,always_xy=True)
    nxe,nye=np.meshgrid(edges(narr.x),edges(narr.y))
    nxx,nyy=narr_fwd.transform(nxe,nye)
    gxe,gye=np.meshgrid(edges(gridmet.lon),edges(gridmet.lat))
    gxx,gyy=forward.transform(gxe,gye)
    ntemp=(narr.air.max('time').values-273.15).astype('float32')
    gtemp=(gridmet.air_temperature.values-273.15).astype('float32')
    dtemp=daymet.tmax.values.astype('float32')
    assert str(daymet.time.values)[:10]==DATE and str(gridmet.day.values)[:10]==DATE
    assert len(narr.time)==8 and np.all(np.diff(narr.time.values)==np.timedelta64(3,'h'))
    assert np.allclose(np.abs(np.diff(daymet.x.values)),1 if daymet.x.attrs['units']=='km' else 1000)
    # Use NOAA's state membership to retain coastal/border stations even where
    # generalized cartographic outlines put their coordinates just off land.
    state_codes='AL AZ AR CA CO CT DE DC FL GA ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY'.split()
    keep=stations.state.isin(state_codes)
    stations=stations.loc[keep].reset_index(drop=True)
    assert len(stations)>1000 and stations.station.is_unique
    assert (stations.quality_flag=='').all()
    stations.to_csv(HERE/f'stations_plotted_{DATE}.csv',index=False)
    cmap=LinearSegmentedColormap.from_list('summer_tmax',['#416b99','#86b8cc','#d5e9dd','#fff1b6','#fec66a','#ee8545','#d34832','#882a36'],N=256)
    norm=Normalize(10,45)
    fig=plt.figure(figsize=(17,10.8))
    panels=[(.025,.505,.465,.355),(.515,.505,.465,.355),(.025,.105,.465,.355),(.515,.105,.465,.355)]
    axes=np.array([fig.add_axes([x,y+.018,w*.665,h*.92]) for x,y,w,h in panels]).reshape(2,2)
    titles=[('A','Daymet (1 km)'),('B','gridMET (~4 km)'),('C','NARR (~32 km; 3-hourly maximum)'),('D','NOAA GHCN-Daily (10 km circles)')]
    for ax,(letter,title),(x,y,w,h) in zip(axes.flat,titles,panels):
        ax.set_aspect('equal')
        ax.set_xlim(*limits[:2]);ax.set_ylim(*limits[2:])
        ax.set_axis_off()
        ax.add_patch(PathPatch(country_path,facecolor='#efefeb',edgecolor='none',zorder=0))
        fig.text(x,y+h+.024,letter,fontsize=18,fontweight='bold',color='#28323c')
        fig.text(x+.035,y+h+.024,title,fontsize=14,fontweight='bold',color='#28323c')
    factor=1000 if daymet.x.attrs['units']=='km' else 1
    dx,dy=edges(daymet.x.values*factor),edges(daymet.y.values*factor)
    # Native Daymet pixels are rendered directly in their source projection.
    artist=axes[0,0].imshow(dtemp,origin='upper' if dy[0]>dy[-1] else 'lower',extent=(dx[0],dx[-1],min(dy),max(dy)),cmap=cmap,norm=norm,interpolation='none',zorder=1,rasterized=True)
    artist.set_clip_path(country_path,axes[0,0].transData)
    for ax,xx,yy,temp in [(axes[0,1],gxx,gyy,gtemp),(axes[1,0],nxx,nyy,ntemp)]:
        artist=ax.pcolormesh(xx,yy,temp,cmap=cmap,norm=norm,shading='flat',edgecolors='none',antialiased=False,rasterized=True,zorder=1)
        artist.set_clip_path(country_path,ax.transData)
    # Geodesic buffers: 72 segments, 10,000 m in every direction on WGS84.
    geod=Geod(ellps='WGS84')
    azimuth=np.arange(0,360,5)
    polygons=[]
    radius_error=[]
    for row in stations.itertuples():
        lons,lats,_=geod.fwd(np.full(72,row.longitude),np.full(72,row.latitude),azimuth,np.full(72,10000.))
        xx,yy=forward.transform(lons,lats)
        polygons.append(np.column_stack([xx,yy]))
        _,_,distance=geod.inv(np.full(72,row.longitude),np.full(72,row.latitude),lons,lats)
        radius_error.append(np.abs(distance-10000).max())
    colors=cmap(norm(stations.tmax_c.values))
    circles=PolyCollection(polygons,facecolors=colors,edgecolors=colors,linewidths=.22,alpha=.8,zorder=7,rasterized=True)
    axes[1,1].add_collection(circles)
    sx,sy=forward.transform(stations.longitude.values,stations.latitude.values)
    axes[1,1].scatter(sx,sy,s=1.15,c=stations.tmax_c.values,cmap=cmap,norm=norm,edgecolors='#363636',linewidths=.13,zorder=8,rasterized=True)
    for ax in axes.flat:
        for lake in lakes:
            ax.add_patch(PathPatch(geometry_path(lake),facecolor='white',edgecolor='#8c9499',lw=.3,zorder=4))
        ax.add_collection(LineCollection(state_lines,colors='#424950',linewidths=.32,alpha=.60,zorder=5))
        ax.add_patch(PathPatch(country_path,facecolor='none',edgecolor='#414b53',lw=.55,zorder=6))
    # Identical Chicago windows make the native cell sizes directly comparable.
    chicago_x,chicago_y=forward.transform(-87.6298,41.8781)
    halfwidth=55000.
    zoom=(chicago_x-halfwidth,chicago_x+halfwidth,chicago_y-halfwidth,chicago_y+halfwidth)
    zoom_frame=box(zoom[0],zoom[2],zoom[1],zoom[3])
    inset_axes=[]
    zoom_grid_shapes=[]
    for index,(ax,(x,y,w,h)) in enumerate(zip(axes.flat,panels)):
        inset=fig.add_axes([x+w*.695,y+.065,w*.302,h*.75])
        inset_axes.append(inset)
        inset.set_aspect('equal')
        inset.set(xlim=zoom[:2],ylim=zoom[2:],xticks=[],yticks=[])
        inset.set_facecolor('#f2f6f8')
        inset.add_patch(PathPatch(country_path,facecolor='#efefeb',edgecolor='none',zorder=0))
        if index==0:
            ix=np.flatnonzero((daymet.x.values*factor>=zoom[0]-1000)&(daymet.x.values*factor<=zoom[1]+1000))
            iy=np.flatnonzero((daymet.y.values*factor>=zoom[2]-1000)&(daymet.y.values*factor<=zoom[3]+1000))
            i0,i1,j0,j1=iy.min(),iy.max()+1,ix.min(),ix.max()+1
            local=dtemp[i0:i1,j0:j1]
            mesh=inset.pcolormesh(dx[j0:j1+1],dy[i0:i1+1],local,cmap=cmap,norm=norm,shading='flat',edgecolors=(.18,.22,.25,.30),linewidth=.14,antialiased=True,rasterized=True,zorder=1)
            mesh.set_clip_path(country_path,inset.transData)
            zoom_grid_shapes.append(list(local.shape))
        elif index in [1,2]:
            xx,yy,temp=(gxx,gyy,gtemp) if index==1 else (nxx,nyy,ntemp)
            # Include cells intersecting the window, including partial edge cells.
            xlo=np.minimum.reduce([xx[:-1,:-1],xx[1:,:-1],xx[:-1,1:],xx[1:,1:]])
            xhi=np.maximum.reduce([xx[:-1,:-1],xx[1:,:-1],xx[:-1,1:],xx[1:,1:]])
            ylo=np.minimum.reduce([yy[:-1,:-1],yy[1:,:-1],yy[:-1,1:],yy[1:,1:]])
            yhi=np.maximum.reduce([yy[:-1,:-1],yy[1:,:-1],yy[:-1,1:],yy[1:,1:]])
            ii,jj=np.where((xlo<zoom[1])&(xhi>zoom[0])&(ylo<zoom[3])&(yhi>zoom[2]))
            i0,i1,j0,j1=ii.min(),ii.max()+1,jj.min(),jj.max()+1
            local=temp[i0:i1,j0:j1]
            mesh=inset.pcolormesh(xx[i0:i1+1,j0:j1+1],yy[i0:i1+1,j0:j1+1],local,cmap=cmap,norm=norm,shading='flat',edgecolors=(.18,.22,.25,.65),linewidth=.35 if index==1 else .7,antialiased=True,rasterized=True,zorder=1)
            mesh.set_clip_path(country_path,inset.transData)
            zoom_grid_shapes.append(list(local.shape))
        else:
            nearby=(sx>=zoom[0]-12000)&(sx<=zoom[1]+12000)&(sy>=zoom[2]-12000)&(sy<=zoom[3]+12000)
            inds=np.flatnonzero(nearby)
            local_colors=colors[inds].copy()
            local_colors[:,3]=.12
            inset.add_collection(PolyCollection([polygons[i] for i in inds],facecolors=local_colors,edgecolors=colors[inds],linewidths=.9,zorder=7))
            inset.scatter(sx[inds],sy[inds],s=17,c=stations.tmax_c.values[inds],cmap=cmap,norm=norm,edgecolors='#303a42',linewidths=.5,zorder=8)
        for lake in lakes:
            if lake.intersects(zoom_frame):
                inset.add_patch(PathPatch(geometry_path(lake),facecolor='#f2f6f8',edgecolor='#6c8491',lw=.7,zorder=4))
        inset.add_collection(LineCollection(state_lines,colors='#46525a',linewidths=.65,alpha=.8,zorder=5))
        inset.add_patch(PathPatch(country_path,facecolor='none',edgecolor='#46525a',lw=.6,zorder=6))
        inset.plot(chicago_x,chicago_y,marker='+',markersize=6,mew=1.2,color='#142a3b',zorder=10)
        inset.annotate('Chicago',(chicago_x,chicago_y),xytext=(6,5),textcoords='offset points',fontsize=8.3,color='#142a3b',zorder=11,bbox={'facecolor':'white','edgecolor':'none','alpha':.85,'pad':1.1})
        # A geodesic 20 km scale is drawn at the same place in each inset.
        inv=Transformer.from_crs(crs,4326,always_xy=True)
        barx,bary=zoom[0]+9000,zoom[2]+11500
        barlon,barlat=inv.transform(barx,bary)
        end_lon,end_lat,_=geod.fwd(barlon,barlat,90,20000)
        endx,endy=forward.transform(end_lon,end_lat)
        inset.plot([barx,endx],[bary,endy],color='#233847',lw=1.4,zorder=12)
        inset.text((barx+endx)/2,bary-4000,'20 km',ha='center',va='top',fontsize=7.5,color='#233847',zorder=12)
        for spine in inset.spines.values():
            spine.set_color('#475c6b');spine.set_linewidth(.85)
        ax.add_patch(Rectangle((zoom[0],zoom[2]),zoom[1]-zoom[0],zoom[3]-zoom[2],fill=False,edgecolor='#173c58',linewidth=1.2,zorder=10))
        connector=ConnectionPatch(xyA=(zoom[1],chicago_y),coordsA=ax.transData,xyB=(zoom[0],chicago_y),coordsB=inset.transData,color='#718695',linewidth=.65,linestyle=(0,(3,3)),zorder=.5)
        fig.add_artist(connector)
    cax=fig.add_axes([.32,.064,.36,.017])
    cb=fig.colorbar(plt.cm.ScalarMappable(norm=norm,cmap=cmap),cax=cax,orientation='horizontal',extend='both',ticks=np.arange(10,46,5))
    cb.outline.set_linewidth(.45);cb.ax.tick_params(labelsize=9,length=3)
    cb.set_label('Maximum air temperature (°C)',fontsize=10,labelpad=6)
    fig.text(.025,.955,'Daily maximum temperature across CONUS and Chicago | July 15, 2012',fontsize=20,fontweight='bold',color='#28323c')
    fig.savefig(HERE/'preview.png',dpi=130,facecolor='white')
    for suffix in ['png','pdf']:
        fig.savefig(HERE/f'conus_tmax_{DATE}.{suffix}',dpi=400,facecolor='white')
    validation={'date':DATE,'daymet_grid_shape':list(dtemp.shape),'daymet_native_spacing_m':float(abs(daymet.x.values[1]-daymet.x.values[0])*factor),'gridmet_shape':list(gtemp.shape),'gridmet_spacing_degrees':float(abs(gridmet.lon.values[1]-gridmet.lon.values[0])),'narr_shape':list(ntemp.shape),'narr_time_utc':[str(t) for t in narr.time.values],'narr_max_coordinate_error_degrees':float(max(lon_error.max(),lat_error.max())),'narr_max_coordinate_error_m':float(coordinate_error.max()),'stations_plotted':len(stations),'noaa_tmax_min_max_c':[float(stations.tmax_c.min()),float(stations.tmax_c.max())],'buffer_max_radius_error_m':float(max(radius_error)),'map_crs_wkt':crs.to_wkt(),'spatial_interpolation':'None: native Daymet raster and projected gridMET/NARR cell corners; no common-grid regridding.'}
    validation['chicago_inset_width_m']=110000
    validation['chicago_inset_grid_shapes']=zoom_grid_shapes
    validation['chicago_inset_bounds_projected_m']=list(zoom)
    (HERE/'validation.json').write_text(json.dumps(validation,indent=2))
    print(json.dumps(validation,indent=2))

if __name__=='__main__': main()

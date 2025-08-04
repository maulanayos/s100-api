import numpy as np
import datetime
from s100py import s111
from s100py.s111 import v1_0

import xarray as xr

ds = xr.open_dataset('madura_D2_roms2024_qck.nc')

#lon = ds.lon_rho.values
#lat = ds.lat_rho.values
#del_x = np.diff(lon[0,:])
#del_y = np.diff(lat[:,0])

u = ds.u_sur_eastward.sel(ocean_time=slice('2024-03-06T19','2024-03-06T19'))
v = ds.v_sur_northward.sel(ocean_time=slice('2024-03-06T19','2024-03-06T19'))

sub_idx = 5
u_sub = u[:,::sub_idx,::sub_idx]
v_sub = v[:,::sub_idx,::sub_idx]

lon_sub = u_sub.lon_rho.values
lat_sub = u_sub.lat_rho.values
del_x = np.diff(lon_sub[0,:])
del_y = np.diff(lat_sub[:,0])

t,m,n = u_sub.shape
print(u_sub)

speed = np.sqrt(u_sub.values**2+v_sub.values**2).astype(np.float64)
direction = (270-np.rad2deg(np.arctan2(v_sub.values,u_sub.values)))%360
#direction = np.arctan2(u.values,v.values).astype(np.float64)

speed[np.isnan(speed)] = -9999.
direction[np.isnan(direction)] = -9999.

grid_properties = {
        'maxx': lon_sub.max(),
        'minx': lon_sub.min(),
        'miny': lat_sub.min(),
        'maxy': lat_sub.max(),
        'cellsize_x': del_x.mean(),
        'cellsize_y': del_y.mean(),
        'nx': n,
        'ny': m
}

print(grid_properties)

datetime_forecast_issuance = datetime.datetime(2024, 3, 6, 19, 0, 0)
#datetime_interval = datetime.timedelta(seconds=3600)

# Example metadata
'''
metadata = {
    'horizontalCRS': 4326,
    'geographicIdentifier': 'JavaSea',
#    'speedUncertainty': -1.0, # Default or Unknown values
#    'directionUncertainty': -1.0, # Default or Unknown values
    'verticalUncertainty': -1.0, # Default or Unknown values
    'horizontalPositionUncertainty': -1.0, # Default or Unknown values
    'surfaceCurrentDepth': 0,
    'depthTypeIndex': 1, # 1:heightOrDepth      
    'commonPointRule': 3, # 3:high
#    'interpolationType': 10, # 10:discrete
    'dataDynamicity': 5, # 5:Hydrodynamic model forecast (F)
    'methodCurrentsProduct': 'Hydrodynamic_Model_Forecasts',
    'dateTimeOfFirstRecord': '20250807T000000Z',
    'verticalCS': 6498,
    'verticalDatumReference': 1,
    'verticalCoordinateBase': 2, # Only allowed valued 2:verticalDatum
    'verticalDatum': 11,
#    'datasetDeliveryInterval': 'PT6H',
    'issueDate': datetime_forecast_issuance,
    'issueTime': datetime_forecast_issuance,
    'epoch': 'G1762',
    'horizontalDatumReference': 'EPSG',
    'horizontalDatumValue': '4326',
    'productSpecification': 'INT.IHO.S-111.1.0.1'
}
'''

metadata_1_0 = {
#        'horizontalCRS': 4326,
        'horizontalDatumReference': 'EPSG',
        'horizontalDatumValue': 4326,
        'epoch': 'G1762',
        'geographicIdentifier': 'MADURA_Strait',
        'speedUncertainty': -1.0,
        'directionUncertainty': -1.0,
        'verticalUncertainty': -1.0,
        'horizontalPositionUncertainty': -1.0,
        'timeUncertainty': -1.0,
        'surfaceCurrentDepth': 0.,
        'depthTypeIndex': 2,
        'commonPointRule': 3,
        'interpolationType': 10,
        'typeOfCurrentData': 6,
#        'verticalCoordinateBase': 2, # Only allowed valued 2:verticalDatum
        'methodCurrentsProduct': 'ROMS_Hydrodynamic_Model_Forecasts',
        'dateTimeOfFirstRecord': '20240306T190000Z'
        }

update_dcf2_meta = {
        'dateTimeOfLastRecord': '20240306T190000Z',
        'numberOfGroups': 1,
        'numberOfTimes': t,
        'timeRecordInterval': 0,
        'num_instances': 1
    }

data_coding_format = 2

h5_filename = "111ROMS_V1_0__.h5"
data_file = s111.v1_0.utils.create_s111(h5_filename, 2)

s111.v1_0.utils.add_metadata(metadata_1_0, data_file)
#s111.utils.add_surface_current_instance(data_file)
data_series_time_001 = datetime_forecast_issuance + datetime.timedelta(hours=1)
s111.v1_0.utils.add_data_from_arrays(speed, direction, data_file, grid_properties, data_series_time_001, data_coding_format)
s111.v1_0.utils.update_metadata(data_file, grid_properties, update_dcf2_meta)

s111.v1_0.utils.write_data_file(data_file)
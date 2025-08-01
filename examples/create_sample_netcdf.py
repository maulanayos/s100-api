#!/usr/bin/env python3
"""
Create a sample NetCDF file for testing the NetCDF to S100 converter API.
"""

import netCDF4
import numpy as np
from pathlib import Path


def create_sample_netcdf():
    """Create a sample NetCDF file with bathymetric data."""
    output_file = Path("examples/sample_data.nc")
    output_file.parent.mkdir(exist_ok=True)
    
    print(f"Creating sample NetCDF file: {output_file}")
    
    # Create NetCDF file
    with netCDF4.Dataset(output_file, 'w', format='NETCDF4') as nc:
        # Create dimensions
        nc.createDimension('lon', 100)
        nc.createDimension('lat', 80)
        nc.createDimension('time', 1)
        
        # Create coordinate variables
        lon_var = nc.createVariable('longitude', 'f8', ('lon',))
        lat_var = nc.createVariable('latitude', 'f8', ('lat',))
        time_var = nc.createVariable('time', 'f8', ('time',))
        
        # Create data variables
        depth_var = nc.createVariable('depth', 'f4', ('lat', 'lon'), 
                                     fill_value=-9999.0, zlib=True)
        uncertainty_var = nc.createVariable('uncertainty', 'f4', ('lat', 'lon'), 
                                          fill_value=-9999.0, zlib=True)
        
        # Set coordinate data
        lon_var[:] = np.linspace(-10.0, 10.0, 100)
        lat_var[:] = np.linspace(50.0, 60.0, 80)
        time_var[:] = [0]  # Time since reference
        
        # Set coordinate attributes
        lon_var.units = 'degrees_east'
        lon_var.long_name = 'longitude'
        lon_var.standard_name = 'longitude'
        
        lat_var.units = 'degrees_north'
        lat_var.long_name = 'latitude'
        lat_var.standard_name = 'latitude'
        
        time_var.units = 'days since 2024-01-01 00:00:00'
        time_var.long_name = 'time'
        time_var.standard_name = 'time'
        
        # Generate synthetic bathymetric data
        lon_grid, lat_grid = np.meshgrid(lon_var[:], lat_var[:])
        
        # Create a synthetic bathymetry surface (deeper in the center)
        depth_data = -50 - 100 * np.exp(-((lon_grid**2 + (lat_grid-55)**2) / 25))
        
        # Add some noise
        depth_data += np.random.normal(0, 2, depth_data.shape)
        
        # Create uncertainty data (higher uncertainty in deeper areas)
        uncertainty_data = 0.5 + 0.1 * np.abs(depth_data / 100)
        
        # Set data
        depth_var[:] = depth_data
        uncertainty_var[:] = uncertainty_data
        
        # Set data variable attributes
        depth_var.units = 'meters'
        depth_var.long_name = 'water depth'
        depth_var.standard_name = 'sea_floor_depth_below_sea_surface'
        depth_var.positive = 'down'
        depth_var.valid_range = [-1000.0, 0.0]
        
        uncertainty_var.units = 'meters'
        uncertainty_var.long_name = 'depth measurement uncertainty'
        uncertainty_var.valid_range = [0.0, 100.0]
        
        # Set global attributes
        nc.title = 'Sample Bathymetric Data'
        nc.institution = 'Example Institution'
        nc.source = 'Synthetic data for testing'
        nc.history = f'Created on {np.datetime64("now")}'
        nc.references = 'NetCDF to S100 Converter API Example'
        nc.comment = 'This is synthetic bathymetric data for testing purposes'
        
        # Geographic extent
        nc.geospatial_lon_min = float(np.min(lon_var[:]))
        nc.geospatial_lon_max = float(np.max(lon_var[:]))
        nc.geospatial_lat_min = float(np.min(lat_var[:]))
        nc.geospatial_lat_max = float(np.max(lat_var[:]))
        
        # Data quality
        nc.data_quality = 'Synthetic data for testing'
        nc.survey_method = 'Simulated multibeam sonar'
        nc.vertical_datum = 'Mean Sea Level'
        
    print(f"Sample NetCDF file created successfully: {output_file}")
    print(f"File size: {output_file.stat().st_size / 1024:.1f} KB")
    
    # Print file info
    print("\nFile contents:")
    with netCDF4.Dataset(output_file, 'r') as nc:
        print(f"  Dimensions: {dict(nc.dimensions)}")
        print(f"  Variables: {list(nc.variables.keys())}")
        print(f"  Global attributes: {len(nc.__dict__)} attributes")


if __name__ == "__main__":
    create_sample_netcdf()

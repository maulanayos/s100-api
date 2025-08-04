"""
Comprehensive tests for S111 NetCDF to S100 converter.
Tests validation, error handling, and conversion functionality.
"""

import pytest
import tempfile
import numpy as np
import netCDF4
from pathlib import Path
from datetime import datetime, timezone
import asyncio
import sys
import os

# Add the parent directory to the path so we can import our modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.s100_metadata import S100Metadata, S100ConversionConfig
from converters.netcdf_to_s100 import NetCDFToS111Converter


class TestS111Converter:
    """Test suite for S111 converter functionality."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.converter = NetCDFToS111Converter()
        self.temp_dir = Path(tempfile.mkdtemp())
        
    def teardown_method(self):
        """Clean up test fixtures."""
        import shutil
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir)
    
    def create_test_netcdf(self, filename: str, include_time: bool = True, 
                          include_velocity: bool = True, valid_coords: bool = True) -> Path:
        """Create a test NetCDF file with surface current data."""
        filepath = self.temp_dir / filename
        
        with netCDF4.Dataset(filepath, 'w') as nc:
            # Create dimensions
            if valid_coords:
                nc.createDimension('longitude', 10)
                nc.createDimension('latitude', 8)
            else:
                nc.createDimension('x', 10)
                nc.createDimension('y', 8)
            
            if include_time:
                nc.createDimension('time', 5)
            
            # Create coordinate variables
            if valid_coords:
                lon_var = nc.createVariable('longitude', 'f4', ('longitude',))
                lat_var = nc.createVariable('latitude', 'f4', ('latitude',))
                lon_var[:] = np.linspace(-10, 10, 10)
                lat_var[:] = np.linspace(30, 40, 8)
                lon_var.units = 'degrees_east'
                lat_var.units = 'degrees_north'
            
            if include_time:
                time_var = nc.createVariable('time', 'f8', ('time',))
                time_var[:] = np.arange(5) * 3600  # hourly data
                time_var.units = 'seconds since 2024-01-01 00:00:00'
            
            # Create velocity variables
            if include_velocity:
                if include_time and valid_coords:
                    dims = ('time', 'latitude', 'longitude')
                    shape = (5, 8, 10)
                elif valid_coords:
                    dims = ('latitude', 'longitude')
                    shape = (8, 10)
                else:
                    dims = ('y', 'x')
                    shape = (8, 10)
                
                u_var = nc.createVariable('u', 'f4', dims)
                v_var = nc.createVariable('v', 'f4', dims)
                
                # Create synthetic current data
                u_data = np.random.normal(0, 0.5, shape)
                v_data = np.random.normal(0, 0.3, shape)
                
                u_var[:] = u_data
                v_var[:] = v_data
                u_var.units = 'm/s'
                v_var.units = 'm/s'
                u_var.standard_name = 'eastward_sea_water_velocity'
                v_var.standard_name = 'northward_sea_water_velocity'
                u_var._FillValue = -9999.0
                v_var._FillValue = -9999.0
            
            # Add global attributes
            nc.title = 'Test Surface Current Data'
            nc.institution = 'Test Institution'
            nc.source = 'Test Model'
            nc.Conventions = 'CF-1.6'
        
        return filepath
    
    def create_test_metadata(self) -> S100Metadata:
        """Create test metadata for S111 conversion."""
        return S100Metadata(
            dataset_identification_number="TEST-S111-001",
            dataset_title="Test S111 Surface Currents",
            dataset_abstract="Test dataset for S111 conversion validation",
            producer_name="Test Producer",
            producer_code="TEST",
            metadata_language="en",
            metadata_character_set="utf8",
            west_bound_longitude=-10.0,
            east_bound_longitude=10.0,
            south_bound_latitude=30.0,
            north_bound_latitude=40.0,
            temporal_extent_begin=datetime(2024, 1, 1, tzinfo=timezone.utc),
            temporal_extent_end=datetime(2024, 1, 1, 4, tzinfo=timezone.utc),
            horizontal_crs="EPSG:4326",
            vertical_crs="EPSG:5714",
            data_quality="Test quality statement",
            lineage="Test data lineage",
            custom_attributes={"method": "Test analysis"}
        )
    
    def test_validate_s111_netcdf_structure_valid(self):
        """Test validation of valid S111 NetCDF structure."""
        netcdf_path = self.create_test_netcdf("valid_s111.nc")
        
        with netCDF4.Dataset(netcdf_path, 'r') as nc_dataset:
            # Should not raise any exceptions
            self.converter._validate_s111_netcdf_structure(nc_dataset)
    
    def test_validate_s111_netcdf_structure_missing_velocity(self):
        """Test validation fails when velocity components are missing."""
        netcdf_path = self.create_test_netcdf("no_velocity.nc", include_velocity=False)
        
        with netCDF4.Dataset(netcdf_path, 'r') as nc_dataset:
            with pytest.raises(ValueError, match="Could not find both u and v"):
                self.converter._validate_s111_netcdf_structure(nc_dataset)
    
    def test_validate_s111_netcdf_structure_invalid_coords(self):
        """Test validation fails when coordinate variables are missing."""
        netcdf_path = self.create_test_netcdf("invalid_coords.nc", valid_coords=False)
        
        with netCDF4.Dataset(netcdf_path, 'r') as nc_dataset:
            with pytest.raises(ValueError, match="longitude.*latitude"):
                self.converter._validate_s111_netcdf_structure(nc_dataset)
    
    def test_extract_s111_coordinates(self):
        """Test extraction of S111 coordinate variables."""
        netcdf_path = self.create_test_netcdf("test_coords.nc")
        
        with netCDF4.Dataset(netcdf_path, 'r') as nc_dataset:
            coords = self.converter._extract_s111_coordinates(nc_dataset)
            
            assert 'longitude' in coords
            assert 'latitude' in coords
            assert 'time' in coords
            assert len(coords['longitude']) == 10
            assert len(coords['latitude']) == 8
            assert len(coords['time']) == 5
    
    def test_extract_current_components(self):
        """Test extraction of current velocity components."""
        netcdf_path = self.create_test_netcdf("test_velocity.nc")
        
        with netCDF4.Dataset(netcdf_path, 'r') as nc_dataset:
            u_var, v_var = self.converter._extract_current_components(nc_dataset)
            
            assert u_var is not None
            assert v_var is not None
            assert u_var.name == 'u'
            assert v_var.name == 'v'
    
    @pytest.mark.asyncio
    async def test_convert_valid_netcdf(self):
        """Test complete conversion of valid NetCDF to S111."""
        netcdf_path = self.create_test_netcdf("valid_conversion.nc")
        output_path = self.temp_dir / "output_s111.h5"
        metadata = self.create_test_metadata()
        
        # Test the conversion
        await self.converter.convert(netcdf_path, metadata, output_path)
        
        # Verify output file was created
        assert output_path.exists()
        assert output_path.stat().st_size > 0
    
    @pytest.mark.asyncio
    async def test_convert_invalid_netcdf(self):
        """Test conversion fails gracefully with invalid NetCDF."""
        netcdf_path = self.create_test_netcdf("invalid.nc", include_velocity=False)
        output_path = self.temp_dir / "output_invalid.h5"
        metadata = self.create_test_metadata()
        
        with pytest.raises(ValueError):
            await self.converter.convert(netcdf_path, metadata, output_path)
    
    def test_calculate_time_interval(self):
        """Test time interval calculation."""
        # Test with regular intervals
        time_data = np.array([0, 3600, 7200, 10800])  # hourly
        interval = self.converter._calculate_time_interval(time_data)
        assert interval == 3600.0
        
        # Test with single time point
        time_data = np.array([0])
        interval = self.converter._calculate_time_interval(time_data)
        assert interval == 0.0
    
    def test_identify_coordinate_variables(self):
        """Test identification of coordinate variables."""
        netcdf_path = self.create_test_netcdf("test_coord_id.nc")
        
        with netCDF4.Dataset(netcdf_path, 'r') as nc_dataset:
            coord_vars = self.converter._identify_coordinate_variables(nc_dataset)
            
            assert 'longitude' in coord_vars
            assert 'latitude' in coord_vars
            assert 'time' in coord_vars


class TestS111ErrorHandling:
    """Test suite for S111 error handling and edge cases."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.converter = NetCDFToS111Converter()
        self.temp_dir = Path(tempfile.mkdtemp())
    
    def teardown_method(self):
        """Clean up test fixtures."""
        import shutil
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir)
    
    def test_missing_netcdf_file(self):
        """Test handling of missing NetCDF file."""
        nonexistent_path = self.temp_dir / "nonexistent.nc"
        output_path = self.temp_dir / "output.h5"
        metadata = S100Metadata(
            dataset_identification_number="TEST",
            dataset_title="Test",
            producer_name="Test",
            producer_code="TEST",
            west_bound_longitude=0, east_bound_longitude=1,
            south_bound_latitude=0, north_bound_latitude=1,
            horizontal_crs="EPSG:4326", vertical_crs="EPSG:5714"
        )
        
        async def test_convert():
            with pytest.raises((FileNotFoundError, OSError)):
                await self.converter.convert(nonexistent_path, metadata, output_path)
        
        asyncio.run(test_convert())
    
    def test_invalid_metadata(self):
        """Test handling of invalid metadata."""
        # Test with missing required fields
        with pytest.raises(ValueError):
            S100Metadata(
                dataset_identification_number="TEST",
                # Missing required fields
            )


if __name__ == "__main__":
    # Run tests if script is executed directly
    pytest.main([__file__, "-v"])

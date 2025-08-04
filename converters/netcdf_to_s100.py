import netCDF4
import numpy as np
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
import logging
from datetime import datetime, timezone

# Import s100py for S-111 handling (specific version)
import s100py
from s100py.s111 import v1_0
from s100py.s111.v1_0 import S111File, S111Root

from models.s100_metadata import S100Metadata, S100ConversionConfig


class S111ConversionError(Exception):
    """Custom exception for S111 conversion errors."""
    pass


class S111ValidationError(S111ConversionError):
    """Custom exception for S111 validation errors."""
    pass


class S111DataError(S111ConversionError):
    """Custom exception for S111 data quality errors."""
    pass


class NetCDFToS111Converter:
    """
    Specialized converter for transforming NetCDF files to S111 (Surface Currents) HDF5 format.
    
    S111 is the S-100 product specification for Surface Currents, containing:
    - Regular grids of surface current velocity components (u, v)
    - Time series data with regular temporal intervals
    - Uncertainty information for current measurements
    - Quality flags and metadata
    
    This converter specifically handles ocean current data from NetCDF to S111 format.
    """
    
    def __init__(self, config: Optional[S100ConversionConfig] = None):
        """
        Initialize the converter.
        
        Args:
            config: Optional conversion configuration
        """
        self.config = config or S100ConversionConfig()
        self.logger = logging.getLogger(__name__)
        
        # S111-specific validation thresholds
        self.max_velocity_magnitude = 10.0  # m/s - reasonable max for surface currents
        self.min_spatial_resolution = 0.001  # degrees - minimum grid resolution
        self.max_spatial_resolution = 1.0    # degrees - maximum grid resolution
    
    async def convert(
        self, 
        netcdf_path: Path, 
        metadata: S100Metadata, 
        output_path: Path
    ) -> None:
        """
        Convert NetCDF file to S111 (Surface Currents) HDF5 format.
        
        Args:
            netcdf_path: Path to input NetCDF file
            metadata: S100 metadata for the conversion
            output_path: Path for output S111 HDF5 file
        """
        self.logger.info(f"Starting S111 conversion: {netcdf_path} -> {output_path}")
        
        # Validate inputs
        if not netcdf_path.exists():
            raise FileNotFoundError(f"NetCDF file not found: {netcdf_path}")
        
        if not metadata.validate_geographic_extent():
            raise ValueError("Invalid geographic extent in metadata")
        
        if not metadata.validate_temporal_extent():
            raise ValueError("Invalid temporal extent in metadata")
        
        # Validate that this is S111 data type
        if metadata.data_type.upper() != 'S111':
            raise ValueError(f"This converter only supports S111 data type, got: {metadata.data_type}")
        
        # Read and validate NetCDF data for S111 requirements
        with netCDF4.Dataset(netcdf_path, 'r') as nc_dataset:
            self._validate_s111_netcdf_structure(nc_dataset)
            
            # Create S111 file using s100py
            await self._create_s111_with_s100py(nc_dataset, metadata, output_path)
    
    def _validate_s111_netcdf_structure(self, nc_dataset: netCDF4.Dataset) -> None:
        """
        Validate that the NetCDF file contains required S111 surface current variables.
        
        Args:
            nc_dataset: Input NetCDF dataset
            
        Raises:
            ValueError: If required S111 variables are missing
        """
        required_vars = ['u', 'v']  # Eastward and northward current components
        required_coords = ['longitude', 'latitude', 'time']
        
        # Check for required current velocity components
        missing_vars = [var for var in required_vars if var not in nc_dataset.variables]
        if missing_vars:
            # Try alternative names
            alt_names = {
                'u': ['u_current', 'eastward_sea_water_velocity', 'UGRD', 'water_u'],
                'v': ['v_current', 'northward_sea_water_velocity', 'VGRD', 'water_v']
            }
            
            for var in missing_vars[:]:
                found = False
                for alt_name in alt_names.get(var, []):
                    if alt_name in nc_dataset.variables:
                        self.logger.info(f"Found {var} as {alt_name}")
                        missing_vars.remove(var)
                        found = True
                        break
                        
        if missing_vars:
            raise ValueError(f"Missing required S111 current velocity variables: {missing_vars}")
        
        # Check for coordinate variables
        missing_coords = []
        for coord in required_coords:
            coord_found = False
            possible_names = {
                'longitude': ['longitude', 'lon', 'LONGITUDE', 'LON'],
                'latitude': ['latitude', 'lat', 'LATITUDE', 'LAT'],
                'time': ['time', 'TIME', 't']
            }
            
            for possible_name in possible_names[coord]:
                if possible_name in nc_dataset.variables or possible_name in nc_dataset.dimensions:
                    coord_found = True
                    break
                    
            if not coord_found:
                missing_coords.append(coord)
                
        if missing_coords:
            raise ValueError(f"Missing required coordinate variables: {missing_coords}")
            
        self.logger.info("NetCDF structure validation passed for S111")
    
    async def _create_s111_with_s100py(
        self, 
        nc_dataset: netCDF4.Dataset, 
        metadata: S100Metadata, 
        output_path: Path
    ) -> None:
        """
        Create S111 file using s100py library for proper S-111 compliance.
        
        Args:
            nc_dataset: Input NetCDF dataset
            metadata: S100 metadata
            output_path: Path for output S111 file
        """
        self.logger.info("Creating S111 file using s100py library")
        
        # Extract data from NetCDF
        coords = self._extract_s111_coordinates(nc_dataset)
        u_var, v_var = self._extract_current_components(nc_dataset)
        
        # Read velocity data
        u_data = self._prepare_velocity_data(u_var)
        v_data = self._prepare_velocity_data(v_var)
        
        # Create S111 file using s100py
        with S111File(str(output_path), 'w') as s111_file:
            # Set global attributes using s100py
            self._set_s111_global_attributes(s111_file, metadata)
            
            # Create surface current coverage
            surface_current = s111_file.create_surface_current(
                longitude=coords['longitude'],
                latitude=coords['latitude'],
                eastward_velocity=u_data,
                northward_velocity=v_data
            )
            
            # Add time information if present
            if 'time' in coords:
                self._add_time_information(surface_current, coords['time'], coords.get('time_var'))
            
            # Add uncertainty information if available
            self._add_uncertainty_information(surface_current, u_var, v_var, metadata)
            
            # Set coordinate reference system
            self._set_coordinate_system(s111_file, metadata)
            
        self.logger.info(f"Successfully created S111 file: {output_path}")
    
    def _prepare_velocity_data(self, velocity_var: netCDF4.Variable) -> np.ndarray:
        """Prepare velocity data for S111 format."""
        data = velocity_var[:]
        
        # Handle masked arrays
        if hasattr(data, 'mask'):
            fill_value = getattr(velocity_var, '_FillValue', -9999.0)
            data = data.filled(fill_value)
        
        return data
    
    def _set_s111_global_attributes(self, s111_file: S111File, metadata: S100Metadata) -> None:
        """Set global attributes using s100py."""
        # Use s100py's built-in attribute setting
        s111_file.root.dataset_identification_number = metadata.dataset_identification_number
        s111_file.root.dataset_title = metadata.dataset_title
        s111_file.root.dataset_abstract = metadata.dataset_abstract or "Surface current data"
        s111_file.root.producer_name = metadata.producer_name
        
        # Geographic extent
        s111_file.root.west_bound_longitude = metadata.west_bound_longitude
        s111_file.root.east_bound_longitude = metadata.east_bound_longitude
        s111_file.root.south_bound_latitude = metadata.south_bound_latitude
        s111_file.root.north_bound_latitude = metadata.north_bound_latitude
        
        # Temporal extent
        if metadata.temporal_extent_begin:
            s111_file.root.temporal_extent_begin = metadata.temporal_extent_begin.isoformat()
        if metadata.temporal_extent_end:
            s111_file.root.temporal_extent_end = metadata.temporal_extent_end.isoformat()
        
        # S111-specific attributes
        s111_file.root.surface_current_depth = 0.0
        s111_file.root.type_of_current_data = 1  # Regular grid
        s111_file.root.method_currents_product = metadata.custom_attributes.get('method', 'Analysis')
        
        # Creation info
        s111_file.root.creation_timestamp = datetime.now(timezone.utc).isoformat()
        s111_file.root.issue_date = datetime.now(timezone.utc).strftime('%Y%m%d')
        
        self.logger.info("Set S111 global attributes using s100py")
    
    def _add_time_information(self, surface_current, time_data: np.ndarray, time_var: Optional[netCDF4.Variable]) -> None:
        """Add time information to surface current coverage."""
        if time_var is not None:
            # Set time attributes using s100py
            surface_current.time_record_interval = self._calculate_time_interval(time_data)
            surface_current.number_of_times = len(time_data)
            
            # Add time units and reference if available
            if hasattr(time_var, 'units'):
                surface_current.time_units = time_var.units
            
            self.logger.info(f"Added time information: {len(time_data)} time steps")
    
    def _add_uncertainty_information(self, surface_current, u_var: netCDF4.Variable, v_var: netCDF4.Variable, metadata: S100Metadata) -> None:
        """Add uncertainty information if available."""
        # Check for uncertainty variables in metadata
        if 'uncertainty' in metadata.custom_attributes:
            uncertainty_value = metadata.custom_attributes['uncertainty']
            surface_current.current_uncertainty = float(uncertainty_value)
            self.logger.info(f"Added uncertainty information: {uncertainty_value}")
        else:
            # Set default uncertainty
            surface_current.current_uncertainty = -1.0  # Unknown
    
    def _set_coordinate_system(self, s111_file: S111File, metadata: S100Metadata) -> None:
        """Set coordinate reference system using s100py."""
        # Extract EPSG code from horizontal CRS
        if ':' in metadata.horizontal_crs:
            epsg_code = int(metadata.horizontal_crs.split(':')[1])
        else:
            epsg_code = 4326  # Default to WGS84
        
        s111_file.root.horizontal_datum_reference = 'EPSG'
        s111_file.root.horizontal_datum_value = epsg_code
        
        self.logger.info(f"Set coordinate system: EPSG:{epsg_code}")
    
    # Legacy h5py methods removed - all functionality now handled by s100py
    
    def _extract_s111_coordinates(self, nc_dataset: netCDF4.Dataset) -> Dict[str, np.ndarray]:
        """Extract coordinate variables for S111."""
        coords = {}
        
        # Extract longitude
        lon_names = ['longitude', 'lon', 'LONGITUDE', 'LON']
        for name in lon_names:
            if name in nc_dataset.variables:
                coords['longitude'] = nc_dataset.variables[name][:]
                break
        
        # Extract latitude
        lat_names = ['latitude', 'lat', 'LATITUDE', 'LAT']
        for name in lat_names:
            if name in nc_dataset.variables:
                coords['latitude'] = nc_dataset.variables[name][:]
                break
        
        # Extract time
        time_names = ['time', 'TIME', 't']
        for name in time_names:
            if name in nc_dataset.variables:
                coords['time'] = nc_dataset.variables[name][:]
                coords['time_var'] = nc_dataset.variables[name]
                break
        
        return coords
    
    def _extract_current_components(self, nc_dataset: netCDF4.Dataset) -> Tuple[netCDF4.Variable, netCDF4.Variable]:
        """Extract u and v current velocity components."""
        u_var = None
        v_var = None
        
        # Find u component (eastward velocity)
        u_names = ['u', 'u_current', 'eastward_sea_water_velocity', 'UGRD', 'water_u']
        for name in u_names:
            if name in nc_dataset.variables:
                u_var = nc_dataset.variables[name]
                break
        
        # Find v component (northward velocity)
        v_names = ['v', 'v_current', 'northward_sea_water_velocity', 'VGRD', 'water_v']
        for name in v_names:
            if name in nc_dataset.variables:
                v_var = nc_dataset.variables[name]
                break
        
        if u_var is None or v_var is None:
            raise ValueError("Could not find both u and v current velocity components")
        
        return u_var, v_var
    
    def _validate_s111_netcdf_structure(self, nc_dataset: netCDF4.Dataset) -> None:
        """Validate that the NetCDF dataset has the required structure for S111 conversion."""
        try:
            self.logger.info("Starting S111 NetCDF structure validation")
            
            # Check file format and conventions
            self._validate_netcdf_format(nc_dataset)
            
            # Check for required velocity components
            u_var, v_var = self._validate_velocity_components(nc_dataset)
            
            # Check for coordinate variables
            coords = self._validate_coordinate_variables(nc_dataset)
            
            # Validate spatial grid properties
            self._validate_spatial_grid(coords)
            
            # Validate velocity data quality
            self._validate_velocity_data_quality(u_var, v_var)
            
            # Check temporal consistency if time dimension exists
            if 'time' in coords:
                self._validate_temporal_consistency(coords['time'])
            
            self.logger.info("NetCDF structure validation passed for S111")
            
        except Exception as e:
            self.logger.error(f"S111 validation failed: {str(e)}")
            if isinstance(e, (S111ValidationError, S111DataError)):
                raise
            else:
                raise S111ValidationError(f"NetCDF validation failed: {str(e)}") from e
    
    def _validate_netcdf_format(self, nc_dataset: netCDF4.Dataset) -> None:
        """Validate that the NetCDF dataset conforms to the required format."""
        # Check for CF conventions (flexible on version)
        conventions = getattr(nc_dataset, 'Conventions', '')
        if 'CF-' not in conventions:
            self.logger.warning(f"NetCDF dataset may not be CF compliant. Conventions: {conventions}")
        
        # Check for required global attributes
        required_attrs = ['title']
        missing_attrs = [attr for attr in required_attrs if not hasattr(nc_dataset, attr)]
        if missing_attrs:
            self.logger.warning(f"Missing recommended global attributes: {missing_attrs}")
    
    def _validate_velocity_components(self, nc_dataset: netCDF4.Dataset) -> Tuple[netCDF4.Variable, netCDF4.Variable]:
        """Validate and extract velocity components."""
        u_names = ['u', 'eastward_sea_water_velocity', 'UGRD', 'U', 'u_velocity']
        v_names = ['v', 'northward_sea_water_velocity', 'VGRD', 'V', 'v_velocity']
        
        u_var = None
        v_var = None
        
        # Find u component
        for name in u_names:
            if name in nc_dataset.variables:
                u_var = nc_dataset.variables[name]
                break
        
        # Find v component
        for name in v_names:
            if name in nc_dataset.variables:
                v_var = nc_dataset.variables[name]
                break
        
        if u_var is None or v_var is None:
            available_vars = list(nc_dataset.variables.keys())
            raise S111ValidationError(
                f"S111 requires both u and v velocity components. "
                f"Available variables: {available_vars}"
            )
        
        # Validate velocity variable attributes
        self._validate_velocity_attributes(u_var, v_var)
        
        return u_var, v_var
    
    def _validate_velocity_attributes(self, u_var: netCDF4.Variable, v_var: netCDF4.Variable) -> None:
        """Validate velocity variable attributes."""
        # Check units
        u_units = getattr(u_var, 'units', '')
        v_units = getattr(v_var, 'units', '')
        
        valid_units = ['m/s', 'm s-1', 'meter/second', 'knots']
        if u_units not in valid_units or v_units not in valid_units:
            self.logger.warning(f"Velocity units may be non-standard: u={u_units}, v={v_units}")
        
        # Check for fill values
        if not hasattr(u_var, '_FillValue') or not hasattr(v_var, '_FillValue'):
            self.logger.warning("Velocity variables missing _FillValue attribute")
    
    def _validate_coordinate_variables(self, nc_dataset: netCDF4.Dataset) -> Dict[str, np.ndarray]:
        """Validate and extract coordinate variables."""
        coords = {}
        
        # Extract longitude
        lon_names = ['longitude', 'lon', 'LONGITUDE', 'LON', 'x']
        for name in lon_names:
            if name in nc_dataset.variables:
                coords['longitude'] = nc_dataset.variables[name][:]
                coords['longitude_var'] = nc_dataset.variables[name]
                break
        
        # Extract latitude
        lat_names = ['latitude', 'lat', 'LATITUDE', 'LAT', 'y']
        for name in lat_names:
            if name in nc_dataset.variables:
                coords['latitude'] = nc_dataset.variables[name][:]
                coords['latitude_var'] = nc_dataset.variables[name]
                break
        
        # Extract time (optional)
        time_names = ['time', 'TIME', 't']
        for name in time_names:
            if name in nc_dataset.variables:
                coords['time'] = nc_dataset.variables[name][:]
                coords['time_var'] = nc_dataset.variables[name]
                break
        
        if 'longitude' not in coords or 'latitude' not in coords:
            available_vars = list(nc_dataset.variables.keys())
            raise S111ValidationError(
                f"S111 requires longitude and latitude coordinates. "
                f"Available variables: {available_vars}"
            )
        
        return coords
    
    def _validate_spatial_grid(self, coords: Dict[str, np.ndarray]) -> None:
        """Validate spatial grid properties."""
        lon_data = coords['longitude']
        lat_data = coords['latitude']
        
        # Check coordinate ranges
        if np.min(lon_data) < -180 or np.max(lon_data) > 180:
            raise S111ValidationError(f"Longitude values out of range [-180, 180]: [{np.min(lon_data)}, {np.max(lon_data)}]")
        
        if np.min(lat_data) < -90 or np.max(lat_data) > 90:
            raise S111ValidationError(f"Latitude values out of range [-90, 90]: [{np.min(lat_data)}, {np.max(lat_data)}]")
        
        # Check grid resolution
        if len(lon_data) > 1:
            lon_res = np.abs(np.median(np.diff(lon_data)))
            if lon_res < self.min_spatial_resolution or lon_res > self.max_spatial_resolution:
                self.logger.warning(f"Longitude resolution may be unusual: {lon_res} degrees")
        
        if len(lat_data) > 1:
            lat_res = np.abs(np.median(np.diff(lat_data)))
            if lat_res < self.min_spatial_resolution or lat_res > self.max_spatial_resolution:
                self.logger.warning(f"Latitude resolution may be unusual: {lat_res} degrees")
        
        # Check for monotonic coordinates
        if not (np.all(np.diff(lon_data) >= 0) or np.all(np.diff(lon_data) <= 0)):
            self.logger.warning("Longitude coordinates are not monotonic")
        
        if not (np.all(np.diff(lat_data) >= 0) or np.all(np.diff(lat_data) <= 0)):
            self.logger.warning("Latitude coordinates are not monotonic")
    
    def _validate_velocity_data_quality(self, u_var: netCDF4.Variable, v_var: netCDF4.Variable) -> None:
        """Validate velocity data quality."""
        try:
            # Sample a subset of data for validation (to avoid memory issues)
            u_sample = u_var[:] if u_var.size < 10000 else u_var.flat[:10000]
            v_sample = v_var[:] if v_var.size < 10000 else v_var.flat[:10000]
            
            # Check for reasonable velocity magnitudes
            if hasattr(u_sample, 'mask'):
                u_sample = u_sample.compressed()
            if hasattr(v_sample, 'mask'):
                v_sample = v_sample.compressed()
            
            if len(u_sample) == 0 or len(v_sample) == 0:
                raise S111DataError("All velocity data appears to be masked/missing")
            
            # Check velocity magnitude
            velocity_magnitude = np.sqrt(u_sample**2 + v_sample**2)
            max_velocity = np.max(velocity_magnitude)
            
            if max_velocity > self.max_velocity_magnitude:
                self.logger.warning(f"High velocity magnitude detected: {max_velocity:.2f} m/s")
            
            # Check for unrealistic values
            if np.any(np.isnan(velocity_magnitude)) or np.any(np.isinf(velocity_magnitude)):
                raise S111DataError("Velocity data contains NaN or infinite values")
            
            # Check data coverage
            valid_data_ratio = len(u_sample) / max(u_var.size, 1)
            if valid_data_ratio < 0.1:
                self.logger.warning(f"Low data coverage: {valid_data_ratio:.1%} valid data")
            
        except Exception as e:
            if isinstance(e, S111DataError):
                raise
            else:
                self.logger.warning(f"Could not validate velocity data quality: {str(e)}")
    
    def _validate_temporal_consistency(self, time_data: np.ndarray) -> None:
        """Validate temporal consistency of time series data."""
        if len(time_data) < 2:
            return
        
        # Check for monotonic time
        if not np.all(np.diff(time_data) >= 0):
            raise S111ValidationError("Time coordinates are not monotonically increasing")
        
        # Check for reasonable time intervals
        time_diffs = np.diff(time_data)
        min_interval = np.min(time_diffs)
        max_interval = np.max(time_diffs)
        
        if min_interval <= 0:
            raise S111ValidationError("Duplicate or decreasing time values detected")
        
        # Check for consistent time intervals (within 10% tolerance)
        median_interval = np.median(time_diffs)
        if max_interval > median_interval * 1.1 or min_interval < median_interval * 0.9:
            self.logger.warning("Irregular time intervals detected")
    
    def _calculate_time_interval(self, time_data: np.ndarray) -> float:
        """Calculate the time interval between records."""
        if len(time_data) < 2:
            return 0.0
        
        # Calculate differences and find the most common interval
        diffs = np.diff(time_data)
        return float(np.median(diffs))
    
    def _identify_coordinate_variables(self, nc_dataset: netCDF4.Dataset) -> Dict[str, Any]:
        """Identify coordinate variables in the NetCDF dataset."""
        coord_vars = {}
        
        # Common coordinate variable names
        coord_names = ['lon', 'longitude', 'lat', 'latitude', 'time', 'depth', 'elevation']
        
        for var_name, var in nc_dataset.variables.items():
            # Check if variable name suggests it's a coordinate
            if any(coord in var_name.lower() for coord in coord_names):
                coord_vars[var_name] = var
            # Check if variable has same name as one of its dimensions
            elif var_name in var.dimensions:
                coord_vars[var_name] = var
        
        return coord_vars
    
    # Legacy coordinate conversion method removed - handled by s100py
    
    # Legacy data variable conversion method removed - handled by s100py
    
    # Legacy target group determination method removed - handled by s100py
    
    def _calculate_chunk_size(self, shape: tuple) -> tuple:
        """Calculate optimal chunk size for HDF5 dataset."""
        if self.config.chunk_size:
            return tuple(self.config.chunk_size[:len(shape)])
        
        # Simple heuristic: aim for chunks of roughly 1MB
        target_size = 1024 * 1024  # 1MB
        element_size = 8  # Assume 8 bytes per element (float64)
        
        chunk_elements = target_size // element_size
        chunk_size = []
        
        for dim_size in shape:
            if chunk_elements <= 0:
                chunk_size.append(1)
            else:
                chunk_dim = min(dim_size, max(1, int(chunk_elements ** (1/len(shape)))))
                chunk_size.append(chunk_dim)
                chunk_elements //= chunk_dim
        
        return tuple(chunk_size)
    
    # Legacy CRS information method removed - handled by s100py
    
    # Legacy discovery metadata method removed - handled by s100py

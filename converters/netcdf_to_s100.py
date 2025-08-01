import netCDF4
import h5py
import numpy as np
from pathlib import Path
from typing import Dict, Any, Optional, List
import logging
from datetime import datetime

from models.s100_metadata import S100Metadata, S100ConversionConfig


class NetCDFToS100Converter:
    """
    Converter class for transforming NetCDF files to S100 HDF5 format.
    
    This converter handles the transformation of NetCDF data to comply with
    S-100 Universal Hydrographic Data Model specifications.
    """
    
    def __init__(self, config: Optional[S100ConversionConfig] = None):
        """
        Initialize the converter.
        
        Args:
            config: Optional conversion configuration
        """
        self.config = config or S100ConversionConfig()
        self.logger = logging.getLogger(__name__)
    
    async def convert(
        self, 
        netcdf_path: Path, 
        metadata: S100Metadata, 
        output_path: Path
    ) -> None:
        """
        Convert NetCDF file to S100 HDF5 format.
        
        Args:
            netcdf_path: Path to input NetCDF file
            metadata: S100 metadata for the conversion
            output_path: Path for output S100 HDF5 file
        """
        self.logger.info(f"Starting conversion: {netcdf_path} -> {output_path}")
        
        # Validate inputs
        if not netcdf_path.exists():
            raise FileNotFoundError(f"NetCDF file not found: {netcdf_path}")
        
        if not metadata.validate_geographic_extent():
            raise ValueError("Invalid geographic extent in metadata")
        
        if not metadata.validate_temporal_extent():
            raise ValueError("Invalid temporal extent in metadata")
        
        # Read NetCDF data
        with netCDF4.Dataset(netcdf_path, 'r') as nc_dataset:
            # Create S100 HDF5 file
            with h5py.File(output_path, 'w') as h5_file:
                await self._create_s100_structure(h5_file, nc_dataset, metadata)
    
    async def _create_s100_structure(
        self, 
        h5_file: h5py.File, 
        nc_dataset: netCDF4.Dataset, 
        metadata: S100Metadata
    ) -> None:
        """
        Create the S100 HDF5 file structure.
        
        Args:
            h5_file: Output HDF5 file handle
            nc_dataset: Input NetCDF dataset
            metadata: S100 metadata
        """
        # Create root groups according to S100 specification
        self._create_root_groups(h5_file, metadata)
        
        # Add global attributes
        self._add_global_attributes(h5_file, metadata)
        
        # Process and convert data
        await self._convert_data_variables(h5_file, nc_dataset, metadata)
        
        # Add coordinate reference system information
        self._add_crs_information(h5_file, metadata)
        
        # Add discovery metadata
        if self.config.create_discovery_metadata:
            self._create_discovery_metadata(h5_file, metadata)
    
    def _create_root_groups(self, h5_file: h5py.File, metadata: S100Metadata) -> None:
        """Create the root group structure for S100."""
        # Standard S100 groups
        groups_to_create = [
            'Group_F',  # Feature information
            'Group_T',  # Temporal information (if applicable)
            'Group_S',  # Spatial information
        ]
        
        for group_name in groups_to_create:
            if group_name not in h5_file:
                h5_file.create_group(group_name)
        
        # Create data-specific groups based on S100 product type
        data_type = metadata.data_type.upper()
        if data_type in ['S102', 'S104', 'S111']:  # Gridded data products
            if 'BathymetryCoverage' not in h5_file:
                h5_file.create_group('BathymetryCoverage')
        elif data_type in ['S101', 'S127']:  # Vector data products
            if 'FeatureInformation' not in h5_file:
                h5_file.create_group('FeatureInformation')
    
    def _add_global_attributes(self, h5_file: h5py.File, metadata: S100Metadata) -> None:
        """Add global attributes to the S100 file."""
        # Required S100 global attributes
        h5_file.attrs['datasetIdentificationNumber'] = metadata.dataset_identification_number
        h5_file.attrs['datasetTitle'] = metadata.dataset_title
        h5_file.attrs['datasetAbstract'] = metadata.dataset_abstract or ""
        h5_file.attrs['producerName'] = metadata.producer_name
        h5_file.attrs['dataType'] = metadata.data_type
        h5_file.attrs['dataCodingFormat'] = metadata.data_coding_format
        h5_file.attrs['metadataLanguage'] = metadata.metadata_language
        h5_file.attrs['metadataCharacterSet'] = metadata.metadata_character_set
        
        # Geographic extent
        h5_file.attrs['westBoundLongitude'] = metadata.west_bound_longitude
        h5_file.attrs['eastBoundLongitude'] = metadata.east_bound_longitude
        h5_file.attrs['southBoundLatitude'] = metadata.south_bound_latitude
        h5_file.attrs['northBoundLatitude'] = metadata.north_bound_latitude
        
        # Temporal extent (if provided)
        if metadata.temporal_extent_begin:
            h5_file.attrs['temporalExtentBegin'] = metadata.temporal_extent_begin.isoformat()
        if metadata.temporal_extent_end:
            h5_file.attrs['temporalExtentEnd'] = metadata.temporal_extent_end.isoformat()
        
        # Data quality and lineage
        if metadata.data_quality:
            h5_file.attrs['dataQuality'] = metadata.data_quality
        if metadata.lineage:
            h5_file.attrs['lineage'] = metadata.lineage
        
        # Creation timestamp
        h5_file.attrs['creationTimestamp'] = datetime.utcnow().isoformat()
        
        # Custom attributes
        for key, value in metadata.custom_attributes.items():
            h5_file.attrs[f'custom_{key}'] = str(value)
    
    async def _convert_data_variables(
        self, 
        h5_file: h5py.File, 
        nc_dataset: netCDF4.Dataset, 
        metadata: S100Metadata
    ) -> None:
        """Convert NetCDF variables to S100 datasets."""
        # Get coordinate variables first
        coord_vars = self._identify_coordinate_variables(nc_dataset)
        
        # Process coordinate variables
        for coord_name, coord_var in coord_vars.items():
            self._convert_coordinate_variable(h5_file, coord_name, coord_var, metadata)
        
        # Process data variables
        data_vars = {name: var for name, var in nc_dataset.variables.items() 
                    if name not in coord_vars}
        
        for var_name, var in data_vars.items():
            await self._convert_data_variable(h5_file, var_name, var, metadata)
    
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
    
    def _convert_coordinate_variable(
        self, 
        h5_file: h5py.File, 
        coord_name: str, 
        coord_var: netCDF4.Variable, 
        metadata: S100Metadata
    ) -> None:
        """Convert a coordinate variable to S100 format."""
        # Read coordinate data
        coord_data = coord_var[:]
        
        # Apply masking if needed
        if hasattr(coord_data, 'mask'):
            coord_data = coord_data.filled(self.config.fill_value or -9999.0)
        
        # Create dataset in appropriate group
        group = h5_file.require_group('Group_S')  # Spatial group for coordinates
        
        # Set up chunking and compression
        chunks = None
        if self.config.enable_chunking and len(coord_data.shape) > 0:
            chunks = self._calculate_chunk_size(coord_data.shape)
        
        dataset = group.create_dataset(
            coord_name,
            data=coord_data,
            compression=self.config.compression,
            compression_opts=self.config.compression_level,
            chunks=chunks
        )
        
        # Add variable attributes
        for attr_name, attr_value in coord_var.__dict__.items():
            dataset.attrs[attr_name] = attr_value
    
    async def _convert_data_variable(
        self, 
        h5_file: h5py.File, 
        var_name: str, 
        var: netCDF4.Variable, 
        metadata: S100Metadata
    ) -> None:
        """Convert a data variable to S100 format."""
        # Read variable data
        var_data = var[:]
        
        # Apply masking and fill values
        if hasattr(var_data, 'mask'):
            fill_value = self.config.fill_value or getattr(var, '_FillValue', -9999.0)
            var_data = var_data.filled(fill_value)
        
        # Apply scale and offset if configured
        if self.config.apply_scale_offset:
            if hasattr(var, 'scale_factor'):
                var_data = var_data * var.scale_factor
            if hasattr(var, 'add_offset'):
                var_data = var_data + var.add_offset
        
        # Determine target group based on data type and S100 product
        target_group = self._determine_target_group(h5_file, var_name, metadata)
        
        # Set up chunking and compression
        chunks = None
        if self.config.enable_chunking and len(var_data.shape) > 1:
            chunks = self._calculate_chunk_size(var_data.shape)
        
        # Create dataset
        dataset = target_group.create_dataset(
            var_name,
            data=var_data,
            compression=self.config.compression,
            compression_opts=self.config.compression_level,
            chunks=chunks
        )
        
        # Add variable attributes
        for attr_name, attr_value in var.__dict__.items():
            if isinstance(attr_value, (str, int, float, np.number)):
                dataset.attrs[attr_name] = attr_value
        
        # Add S100-specific attributes
        if var_name in metadata.units:
            dataset.attrs['units'] = metadata.units[var_name]
        
        # Add uncertainty information if available
        if f'{var_name}_uncertainty' in metadata.custom_attributes:
            dataset.attrs['uncertainty'] = metadata.custom_attributes[f'{var_name}_uncertainty']
    
    def _determine_target_group(
        self, 
        h5_file: h5py.File, 
        var_name: str, 
        metadata: S100Metadata
    ) -> h5py.Group:
        """Determine the appropriate HDF5 group for a variable."""
        data_type = metadata.data_type.upper()
        
        # Default to feature group
        if data_type in ['S102', 'S104', 'S111']:
            return h5_file.require_group('BathymetryCoverage')
        else:
            return h5_file.require_group('Group_F')
    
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
    
    def _add_crs_information(self, h5_file: h5py.File, metadata: S100Metadata) -> None:
        """Add coordinate reference system information."""
        crs_group = h5_file.require_group('Group_S')
        
        # Add horizontal CRS
        crs_group.attrs['horizontalCRS'] = metadata.horizontal_crs
        
        # Add vertical CRS if provided
        if metadata.vertical_crs:
            crs_group.attrs['verticalCRS'] = metadata.vertical_crs
        
        # Add grid information if available
        if metadata.grid_origin_longitude is not None:
            crs_group.attrs['gridOriginLongitude'] = metadata.grid_origin_longitude
            crs_group.attrs['gridOriginLatitude'] = metadata.grid_origin_latitude
            crs_group.attrs['gridSpacingLongitudinal'] = metadata.grid_spacing_longitudinal
            crs_group.attrs['gridSpacingLatitudinal'] = metadata.grid_spacing_latitudinal
            crs_group.attrs['numPointsLongitudinal'] = metadata.num_points_longitudinal
            crs_group.attrs['numPointsLatitudinal'] = metadata.num_points_latitudinal
    
    def _create_discovery_metadata(self, h5_file: h5py.File, metadata: S100Metadata) -> None:
        """Create discovery metadata group."""
        discovery_group = h5_file.require_group('DiscoveryMetadata')
        
        # Add discovery metadata attributes
        discovery_group.attrs['datasetIdentificationNumber'] = metadata.dataset_identification_number
        discovery_group.attrs['datasetTitle'] = metadata.dataset_title
        discovery_group.attrs['datasetAbstract'] = metadata.dataset_abstract or ""
        discovery_group.attrs['producerName'] = metadata.producer_name
        
        if metadata.producer_contact:
            discovery_group.attrs['producerContact'] = metadata.producer_contact

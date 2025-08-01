from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from datetime import datetime


class S100Metadata(BaseModel):
    """
    S100 metadata model for NetCDF to S100 conversion.
    Based on S-100 Universal Hydrographic Data Model specifications.
    """
    
    # Dataset identification
    dataset_identification_number: str = Field(..., description="Unique dataset identification number")
    dataset_title: str = Field(..., description="Title of the dataset")
    dataset_abstract: Optional[str] = Field(None, description="Abstract or description of the dataset")
    
    # Geographic extent
    west_bound_longitude: float = Field(..., description="Western-most coordinate of the dataset")
    east_bound_longitude: float = Field(..., description="Eastern-most coordinate of the dataset")
    south_bound_latitude: float = Field(..., description="Southern-most coordinate of the dataset")
    north_bound_latitude: float = Field(..., description="Northern-most coordinate of the dataset")
    
    # Temporal extent
    temporal_extent_begin: Optional[datetime] = Field(None, description="Beginning of temporal extent")
    temporal_extent_end: Optional[datetime] = Field(None, description="End of temporal extent")
    
    # Data quality
    data_quality: Optional[str] = Field("Unknown", description="Data quality information")
    lineage: Optional[str] = Field(None, description="Data lineage information")
    
    # Coordinate reference system
    horizontal_crs: str = Field("EPSG:4326", description="Horizontal coordinate reference system")
    vertical_crs: Optional[str] = Field(None, description="Vertical coordinate reference system")
    
    # Data organization
    data_type: str = Field(..., description="Type of S100 data (e.g., S102, S104, S111)")
    data_coding_format: str = Field("HDF5", description="Data coding format")
    
    # Producer information
    producer_name: str = Field(..., description="Name of the data producer")
    producer_contact: Optional[str] = Field(None, description="Contact information for the producer")
    
    # Additional metadata
    metadata_language: str = Field("en", description="Language of the metadata")
    metadata_character_set: str = Field("UTF-8", description="Character set of the metadata")
    
    # Custom attributes for specific S100 products
    custom_attributes: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Custom attributes specific to the S100 product")
    
    # Data variables mapping
    variable_mapping: Optional[Dict[str, str]] = Field(
        default_factory=dict, 
        description="Mapping from NetCDF variables to S100 feature attributes"
    )
    
    # Grid information
    grid_origin_longitude: Optional[float] = Field(None, description="Grid origin longitude")
    grid_origin_latitude: Optional[float] = Field(None, description="Grid origin latitude")
    grid_spacing_longitudinal: Optional[float] = Field(None, description="Grid spacing in longitudinal direction")
    grid_spacing_latitudinal: Optional[float] = Field(None, description="Grid spacing in latitudinal direction")
    num_points_longitudinal: Optional[int] = Field(None, description="Number of points in longitudinal direction")
    num_points_latitudinal: Optional[int] = Field(None, description="Number of points in latitudinal direction")
    
    # Units and scaling
    units: Optional[Dict[str, str]] = Field(default_factory=dict, description="Units for each variable")
    scale_factors: Optional[Dict[str, float]] = Field(default_factory=dict, description="Scale factors for variables")
    add_offsets: Optional[Dict[str, float]] = Field(default_factory=dict, description="Add offsets for variables")
    
    # Validation
    def validate_geographic_extent(self) -> bool:
        """Validate that geographic extent is reasonable."""
        return (
            -180 <= self.west_bound_longitude <= 180 and
            -180 <= self.east_bound_longitude <= 180 and
            -90 <= self.south_bound_latitude <= 90 and
            -90 <= self.north_bound_latitude <= 90 and
            self.west_bound_longitude < self.east_bound_longitude and
            self.south_bound_latitude < self.north_bound_latitude
        )
    
    def validate_temporal_extent(self) -> bool:
        """Validate temporal extent if provided."""
        if self.temporal_extent_begin and self.temporal_extent_end:
            return self.temporal_extent_begin < self.temporal_extent_end
        return True
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class S100ConversionConfig(BaseModel):
    """Configuration for NetCDF to S100 conversion process."""
    
    # Compression settings
    compression: str = Field("gzip", description="Compression algorithm for HDF5")
    compression_level: int = Field(6, description="Compression level (0-9)")
    
    # Chunking settings
    enable_chunking: bool = Field(True, description="Enable HDF5 chunking")
    chunk_size: Optional[List[int]] = Field(None, description="Custom chunk sizes")
    
    # Data processing options
    fill_value: Optional[float] = Field(None, description="Fill value for missing data")
    apply_scale_offset: bool = Field(True, description="Apply scale and offset transformations")
    
    # Quality control
    validate_data_ranges: bool = Field(True, description="Validate data is within expected ranges")
    remove_invalid_data: bool = Field(False, description="Remove data points that fail validation")
    
    # Output options
    include_metadata_groups: bool = Field(True, description="Include metadata groups in output")
    create_discovery_metadata: bool = Field(True, description="Create discovery metadata")

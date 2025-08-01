# NetCDF to S100 Converter API

A FastAPI-based web service for converting NetCDF files to S100 HDF5 format, compliant with the S-100 Universal Hydrographic Data Model specifications.

## Features

- **RESTful API** for NetCDF to S100 conversion
- **File Upload Support** for NetCDF files with metadata
- **S100 Compliance** following Universal Hydrographic Data Model
- **Flexible Metadata** support with validation
- **HDF5 Output** with compression and chunking
- **Async Processing** for better performance
- **Interactive Documentation** with FastAPI/OpenAPI

## Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd s100-api
```

2. Install dependencies using uv (recommended) or pip:
```bash
# Using uv
uv sync

# Or using pip
pip install -e .
```

## Quick Start

1. **Start the API server:**
```bash
python -m uvicorn main:app --reload
```

2. **Create a sample NetCDF file:**
```bash
python examples/create_sample_netcdf.py
```

3. **Test the API:**
```bash
python examples/example_usage.py
```

4. **Access the interactive documentation:**
   - Open your browser to `http://localhost:8000/docs`

## API Endpoints

### `GET /`
Root endpoint with API information and available endpoints.

### `GET /health`
Health check endpoint for monitoring.

### `POST /convert`
Convert NetCDF file to S100 format.

**Parameters:**
- `netcdf_file`: NetCDF file to convert (multipart/form-data)
- `metadata`: S100 metadata as JSON string (form field)

**Response:**
- Returns the converted S100 .h5 file for download

### `POST /validate-metadata`
Validate S100 metadata without performing conversion.

**Parameters:**
- `metadata`: S100 metadata as JSON string

**Response:**
- JSON object with validation results

## Metadata Format

The API expects S100 metadata in JSON format. Here's an example:

```json
{
  "dataset_identification_number": "S102_001_2024",
  "dataset_title": "Example Bathymetric Surface",
  "dataset_abstract": "Example bathymetric data converted from NetCDF to S100 format",
  "west_bound_longitude": -180.0,
  "east_bound_longitude": 180.0,
  "south_bound_latitude": -90.0,
  "north_bound_latitude": 90.0,
  "data_type": "S102",
  "producer_name": "Example Data Producer",
  "producer_contact": "contact@example.com",
  "horizontal_crs": "EPSG:4326",
  "variable_mapping": {
    "depth": "bathymetry",
    "uncertainty": "bathymetry_uncertainty"
  },
  "units": {
    "depth": "meters",
    "uncertainty": "meters"
  },
  "custom_attributes": {
    "survey_date": "2024-01-01",
    "survey_method": "multibeam"
  }
}
```

### Required Fields
- `dataset_identification_number`: Unique identifier for the dataset
- `dataset_title`: Human-readable title
- `west_bound_longitude`, `east_bound_longitude`: Longitude bounds (-180 to 180)
- `south_bound_latitude`, `north_bound_latitude`: Latitude bounds (-90 to 90)
- `data_type`: S100 product type (e.g., "S102", "S104", "S111")
- `producer_name`: Name of the data producer

### Optional Fields
- `dataset_abstract`: Description of the dataset
- `temporal_extent_begin/end`: Time bounds (ISO format)
- `horizontal_crs`: Coordinate reference system (default: "EPSG:4326")
- `vertical_crs`: Vertical coordinate system
- `variable_mapping`: Map NetCDF variables to S100 attributes
- `units`: Units for each variable
- `custom_attributes`: Additional metadata
- Grid information: `grid_origin_*`, `grid_spacing_*`, `num_points_*`

## Supported S100 Products

The converter supports various S100 product specifications:

- **S102**: Bathymetric Surface
- **S104**: Water Level Information for Surface Navigation
- **S111**: Surface Currents
- **S101**: Electronic Navigational Charts (ENC)
- **S127**: Marine Traffic Management

## Project Structure

```
s100-api/
├── main.py                 # FastAPI application
├── models/
│   ├── __init__.py
│   └── s100_metadata.py    # Pydantic models for S100 metadata
├── converters/
│   ├── __init__.py
│   └── netcdf_to_s100.py   # Core conversion logic
├── utils/
│   ├── __init__.py
│   └── file_handler.py     # File handling utilities
├── examples/
│   ├── create_sample_netcdf.py  # Generate sample data
│   └── example_usage.py         # API usage examples
├── tests/                  # Test files
├── pyproject.toml         # Project dependencies
└── README.md              # This file
```

## Development

### Running Tests
```bash
python -m pytest tests/
```

### Code Formatting
```bash
black .
ruff check .
```

### Adding New S100 Products

1. Update the `S100Metadata` model in `models/s100_metadata.py`
2. Modify the converter logic in `converters/netcdf_to_s100.py`
3. Add product-specific group structures and attributes
4. Update tests and documentation

## Configuration

The converter supports various configuration options through the `S100ConversionConfig` model:

- **Compression**: HDF5 compression algorithm and level
- **Chunking**: Enable/disable chunking and custom chunk sizes
- **Data Processing**: Fill values, scale/offset application
- **Quality Control**: Data validation and error handling
- **Output Options**: Metadata groups and discovery metadata

## Error Handling

The API provides detailed error messages for:
- Invalid NetCDF files
- Malformed metadata JSON
- Geographic/temporal extent validation errors
- File processing errors
- S100 compliance issues

## Performance Considerations

- Files are processed asynchronously
- Temporary files are automatically cleaned up
- HDF5 compression reduces output file size
- Chunking optimizes read/write performance
- Memory usage is optimized for large datasets

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new functionality
5. Submit a pull request

## License

[Add your license information here]

## Support

For questions, issues, or feature requests, please [create an issue](link-to-issues) in the repository.

## References

- [S-100 Universal Hydrographic Data Model](https://iho.int/en/s-100-universal-hydrographic-data-model)
- [NetCDF Documentation](https://unidata.github.io/netcdf4-python/)
- [HDF5 Documentation](https://docs.h5py.org/)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
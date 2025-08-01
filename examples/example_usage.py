#!/usr/bin/env python3
"""
Example script demonstrating how to use the NetCDF to S100 API.
"""

import requests
import json
from pathlib import Path


def create_example_metadata():
    """Create example S100 metadata."""
    metadata = {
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
        "metadata_language": "en",
        "metadata_character_set": "UTF-8",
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
            "survey_method": "multibeam",
            "vertical_datum": "MSL"
        }
    }
    return metadata


def test_api_endpoints():
    """Test the API endpoints."""
    base_url = "http://localhost:8000"
    
    print("Testing NetCDF to S100 Converter API")
    print("=" * 50)
    
    # Test health check
    print("1. Testing health check...")
    try:
        response = requests.get(f"{base_url}/health")
        print(f"   Status: {response.status_code}")
        print(f"   Response: {response.json()}")
    except requests.exceptions.ConnectionError:
        print("   Error: API server is not running. Start it with: python -m uvicorn main:app --reload")
        return
    
    # Test root endpoint
    print("\n2. Testing root endpoint...")
    response = requests.get(f"{base_url}/")
    print(f"   Status: {response.status_code}")
    print(f"   Response: {response.json()}")
    
    # Test metadata validation
    print("\n3. Testing metadata validation...")
    metadata = create_example_metadata()
    response = requests.post(
        f"{base_url}/validate-metadata",
        data={"metadata": json.dumps(metadata)}
    )
    print(f"   Status: {response.status_code}")
    print(f"   Response: {response.json()}")
    
    # Test file conversion (requires a NetCDF file)
    print("\n4. Testing file conversion...")
    print("   Note: This requires a NetCDF file. Create a sample NetCDF file first.")
    print("   Example command to create a sample NetCDF file:")
    print("   python examples/create_sample_netcdf.py")
    
    # Check if sample file exists
    sample_file = Path("examples/sample_data.nc")
    if sample_file.exists():
        print(f"   Found sample file: {sample_file}")
        try:
            with open(sample_file, 'rb') as f:
                files = {"netcdf_file": ("sample_data.nc", f, "application/octet-stream")}
                data = {"metadata": json.dumps(metadata)}
                
                response = requests.post(
                    f"{base_url}/convert",
                    files=files,
                    data=data
                )
                
                print(f"   Status: {response.status_code}")
                if response.status_code == 200:
                    # Save the returned file
                    output_file = Path("examples/converted_s100.h5")
                    with open(output_file, 'wb') as out_f:
                        out_f.write(response.content)
                    print(f"   Converted file saved to: {output_file}")
                else:
                    print(f"   Error: {response.text}")
        except Exception as e:
            print(f"   Error during conversion: {e}")
    else:
        print(f"   Sample file not found: {sample_file}")
        print("   Run 'python examples/create_sample_netcdf.py' to create a sample file")


if __name__ == "__main__":
    test_api_endpoints()

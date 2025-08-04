from fastapi import FastAPI, File, UploadFile, Form, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
import tempfile
import os
from pathlib import Path
import json
from typing import Optional

from converters.netcdf_to_s100 import NetCDFToS111Converter
from models.s100_metadata import S100Metadata
from utils.file_handler import FileHandler

app = FastAPI(
    title="NetCDF to S100 Converter API",
    description="API for converting NetCDF files to S100 .h5 format",
    version="0.1.0"
)

# Initialize S111 converter
converter = NetCDFToS111Converter()
file_handler = FileHandler()


@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "message": "NetCDF to S100 Converter API",
        "version": "0.1.0",
        "endpoints": {
            "/convert": "POST - Convert NetCDF to S100 format",
            "/health": "GET - Health check",
            "/docs": "GET - API documentation"
        }
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "netcdf-to-s100-converter"}


@app.post("/convert")
async def convert_netcdf_to_s100(
    netcdf_file: UploadFile = File(..., description="NetCDF file to convert"),
    metadata: str = Form(..., description="S100 metadata as JSON string")
):
    """
    Convert NetCDF file to S100 format.
    
    Args:
        netcdf_file: The NetCDF file to convert
        metadata: JSON string containing S100 metadata
    
    Returns:
        FileResponse: The converted S100 .h5 file
    """
    try:
        # Validate file type
        if not netcdf_file.filename.endswith('.nc'):
            raise HTTPException(status_code=400, detail="File must be a NetCDF (.nc) file")
        
        # Parse metadata
        try:
            metadata_dict = json.loads(metadata)
            s100_metadata = S100Metadata(**metadata_dict)
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="Invalid JSON in metadata")
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Invalid metadata: {str(e)}")
        
        # Create temporary directory for processing
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            
            # Save uploaded NetCDF file
            netcdf_path = temp_path / netcdf_file.filename
            await file_handler.save_upload_file(netcdf_file, netcdf_path)
            
            # Generate output filename
            output_filename = f"{Path(netcdf_file.filename).stem}_s100.h5"
            output_path = temp_path / output_filename
            
            # Convert NetCDF to S100
            await converter.convert(
                netcdf_path=netcdf_path,
                metadata=s100_metadata,
                output_path=output_path
            )
            
            # Return the converted file
            return FileResponse(
                path=str(output_path),
                filename=output_filename,
                media_type="application/octet-stream"
            )
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Conversion failed: {str(e)}")


@app.post("/validate-metadata")
async def validate_metadata(metadata: str = Form(...)):
    """
    Validate S100 metadata without performing conversion.
    
    Args:
        metadata: JSON string containing S100 metadata
    
    Returns:
        dict: Validation result
    """
    try:
        metadata_dict = json.loads(metadata)
        s100_metadata = S100Metadata(**metadata_dict)
        return {
            "valid": True,
            "message": "Metadata is valid",
            "parsed_metadata": s100_metadata.dict()
        }
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON in metadata")
    except Exception as e:
        return {
            "valid": False,
            "message": f"Invalid metadata: {str(e)}"
        }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
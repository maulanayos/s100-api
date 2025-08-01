import aiofiles
from pathlib import Path
from fastapi import UploadFile
import shutil
from typing import Union


class FileHandler:
    """Utility class for handling file operations in the API."""
    
    async def save_upload_file(self, upload_file: UploadFile, destination: Union[str, Path]) -> Path:
        """
        Save an uploaded file to the specified destination.
        
        Args:
            upload_file: The uploaded file from FastAPI
            destination: Path where to save the file
            
        Returns:
            Path: The path where the file was saved
        """
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        
        async with aiofiles.open(destination, 'wb') as f:
            while content := await upload_file.read(1024 * 1024):  # Read in 1MB chunks
                await f.write(content)
        
        return destination
    
    def validate_netcdf_file(self, file_path: Path) -> bool:
        """
        Validate that the file is a valid NetCDF file.
        
        Args:
            file_path: Path to the NetCDF file
            
        Returns:
            bool: True if valid NetCDF file
        """
        try:
            import netCDF4
            with netCDF4.Dataset(file_path, 'r') as nc:
                # Basic validation - check if we can read the file
                return True
        except Exception:
            return False
    
    def get_netcdf_info(self, file_path: Path) -> dict:
        """
        Extract basic information from a NetCDF file.
        
        Args:
            file_path: Path to the NetCDF file
            
        Returns:
            dict: Information about the NetCDF file
        """
        try:
            import netCDF4
            with netCDF4.Dataset(file_path, 'r') as nc:
                info = {
                    'dimensions': dict(nc.dimensions.items()),
                    'variables': list(nc.variables.keys()),
                    'global_attributes': dict(nc.__dict__),
                    'file_format': nc.file_format
                }
                
                # Get variable information
                var_info = {}
                for var_name, var in nc.variables.items():
                    var_info[var_name] = {
                        'dimensions': var.dimensions,
                        'shape': var.shape,
                        'dtype': str(var.dtype),
                        'attributes': dict(var.__dict__)
                    }
                info['variable_details'] = var_info
                
                return info
        except Exception as e:
            return {'error': str(e)}
    
    def cleanup_temp_files(self, temp_dir: Path) -> None:
        """
        Clean up temporary files and directories.
        
        Args:
            temp_dir: Path to temporary directory to clean up
        """
        if temp_dir.exists() and temp_dir.is_dir():
            shutil.rmtree(temp_dir)
    
    def ensure_directory(self, directory: Union[str, Path]) -> Path:
        """
        Ensure a directory exists, create if it doesn't.
        
        Args:
            directory: Directory path
            
        Returns:
            Path: The directory path
        """
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        return directory

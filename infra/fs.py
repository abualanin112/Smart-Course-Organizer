import os
import shutil
from typing import List, Tuple, Generator, Union

class FileSystemAdapter:
    def scandir(self, path: str) -> Generator[os.DirEntry, None, None]:
        return os.scandir(path)

    def walk(self, top: str, topdown: bool = True) -> Generator[Tuple[str, List[str], List[str]], None, None]:
        return os.walk(top, topdown=topdown)

    def rename(self, src: str, dst: str):
        os.rename(src, dst)

    def exists(self, path: str) -> bool:
        return os.path.exists(path)

    def is_file(self, path: str) -> bool:
        return os.path.isfile(path)

    def is_dir(self, path: str) -> bool:
        return os.path.isdir(path)

    def mkdir(self, path: str):
        os.makedirs(path, exist_ok=True)
        
    def get_size(self, path: str) -> int:
        return os.path.getsize(path)

    def copy(self, src: str, dst: str):
        shutil.copy2(src, dst)


import sys
import os

project_root = os.getcwd()
lib_dir = os.path.join(project_root, "lib")

if os.path.exists(lib_dir):
    sys.path.insert(0, lib_dir)
    win32_dir = os.path.join(lib_dir, "win32")
    win32_lib_dir = os.path.join(win32_dir, "lib")
    pywin32_system32 = os.path.join(lib_dir, "pywin32_system32")
    
    for d in [lib_dir, win32_dir, win32_lib_dir]:
        if os.path.exists(d) and d not in sys.path:
            sys.path.insert(0, d)
            
    if os.path.exists(pywin32_system32):
        os.environ['PATH'] = pywin32_system32 + os.pathsep + os.environ.get('PATH', '')
        if hasattr(os, 'add_dll_directory'):
            print(f"Adding DLL directory: {pywin32_system32}")
            os.add_dll_directory(pywin32_system32)

try:
    from win10toast import ToastNotifier
    print("SUCCESS: win10toast imported")
except Exception as e:
    print(f"FAILED: {e}")
    import traceback
    traceback.print_exc()

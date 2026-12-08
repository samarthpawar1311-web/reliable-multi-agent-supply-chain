import os
import sys
import zipfile
from pathlib import Path

def create_clean_zip():
    project_dir = Path(__file__).resolve().parent
    parent_dir = project_dir.parent
    zip_path = parent_dir / "reliable-multi-agent-supply-chain-FINAL.zip"

    print(f"Creating clean ZIP from {project_dir} to {zip_path}...")

    # Exclude patterns
    exclude_dirs = {"venv", ".venv", "__pycache__", ".git", ".pytest_cache", ".idea", ".vscode"}
    exclude_exts = {".pyc", ".pyo", ".pyd", ".log", ".tmp"}
    exclude_files = {".env", "make_clean_zip.py"}

    total_files = 0
    total_uncompressed_bytes = 0

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zip_file:
        for root, dirs, files in os.walk(project_dir):
            # Prune excluded directories
            dirs[:] = [d for d in dirs if d not in exclude_dirs and not d.startswith("__pycache__")]

            for file in files:
                if file in exclude_files:
                    continue
                file_ext = os.path.splitext(file)[1].lower()
                if file_ext in exclude_exts:
                    continue

                full_path = Path(root) / file
                rel_path = full_path.relative_to(project_dir)

                # Destination inside zip starts with clean project root
                archive_name = f"reliable-multi-agent-supply-chain/{rel_path.as_posix()}"
                zip_file.write(full_path, archive_name)
                total_files += 1
                total_uncompressed_bytes += full_path.stat().st_size

    zip_size_mb = zip_path.stat().st_size / (1024 * 1024)
    print(f"Successfully created: {zip_path}")
    print(f"Total files archived: {total_files}")
    print(f"Archive size: {zip_size_mb:.2f} MB")

    # Verification
    print("\nVerifying ZIP contents...")
    with zipfile.ZipFile(zip_path, "r") as z:
        names = z.namelist()
        has_venv = any("venv/" in n for n in names)
        has_pycache = any("__pycache__" in n for n in names)
        has_pyc = any(n.endswith(".pyc") for n in names)
        has_env = any(n.endswith("/.env") for n in names)
        has_backend = any("reliable-multi-agent-supply-chain/backend/main.py" == n for n in names)
        has_frontend = any("reliable-multi-agent-supply-chain/frontend/index.html" == n for n in names)
        has_models = any("reliable-multi-agent-supply-chain/models/" in n for n in names)
        has_dataset = any("reliable-multi-agent-supply-chain/data/" in n for n in names)

        print(f"  - Clean single root prefix: {all(n.startswith('reliable-multi-agent-supply-chain/') for n in names)}")
        print(f"  - No venv included: {not has_venv}")
        print(f"  - No __pycache__ included: {not has_pycache}")
        print(f"  - No .pyc included: {not has_pyc}")
        print(f"  - No secrets (.env) included: {not has_env}")
        print(f"  - Backend present: {has_backend}")
        print(f"  - Frontend present: {has_frontend}")
        print(f"  - ML Models present: {has_models}")
        print(f"  - Datasets present: {has_dataset}")

        assert not has_venv, "Verification Failed: venv found in zip"
        assert not has_pycache, "Verification Failed: __pycache__ found in zip"
        assert not has_pyc, "Verification Failed: .pyc found in zip"
        assert has_backend, "Verification Failed: backend/main.py missing"
        assert has_frontend, "Verification Failed: frontend/index.html missing"
        assert has_models, "Verification Failed: models missing"

    print("\nZIP VERIFICATION 100% SUCCESSFUL!")

if __name__ == "__main__":
    create_clean_zip()

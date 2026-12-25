"""The flags of .cargo/config.toml, plus ones that keep this computer's folder names out of the program."""
import subprocess
import tomllib
from pathlib import Path

flags = tomllib.loads(Path('.cargo/config.toml').read_text())['build']['rustflags']
root = subprocess.run(['rustc', '--print', 'sysroot'], capture_output=True, text=True, check=True).stdout.strip()
for folder, name in ((Path.home() / '.cargo/registry/src', 'crates'), (root, 'rust'), (Path.cwd(), 'app')):
    flags.append(f'--remap-path-prefix={folder}={name}')
print('\x1f'.join(flags), end='')

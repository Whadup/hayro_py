#! /bin/bash

set -exuo pipefail

rm -rf build dist *.egg-info

source .cross-venv/bin/activate

# Set this to the name of the wasix toolchain you have locally
# if you're not building your toolchain from source.
rustup override set wasix

export PYO3_CROSS_LIB_DIR=$(realpath ../cpython-install/root/usr/local/lib/)
export CARGO_BUILD_TARGET=wasm32-wasmer-wasi-dl
export RUSTFLAGS="-C link-arg=-Bsymbolic --verbose"
# --ignore-rust-version: the wasix rust toolchain reports 1.90.0-dev, which fails
# hayro's declared MSRV (1.92) even though it compiles fine.
python -m build --wheel . --no-isolation -C build-args="--ignore-rust-version"

cd dist
WHEEL=$(ls hayro_py-*.whl)
mkdir temp
unzip "$WHEEL" -d temp
SO=$(ls temp/hayro_py/_hayro_py*.so)
wasm-opt \
  "$SO" \
  -o "$SO" \
  --emit-exnref \
  --enable-threads --enable-mutable-globals --enable-bulk-memory \
  --enable-bulk-memory-opt --enable-exception-handling \
  --no-validation
rm "$WHEEL"
cd temp
zip -r "../$WHEEL" ./
cd ..
rm -rf temp

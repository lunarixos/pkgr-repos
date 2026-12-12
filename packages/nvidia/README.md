# NVIDIA driver

Install the driver on a Turing or newer NVIDIA GPU. Run a system upgrade
first so the installed kernel and the packaged modules match.

```sh
sudo pkgr upgrade --all
sudo pkgr install nvidia
sudo reboot
nvidia-smi
```

The package uses NVIDIA's open kernel modules with the proprietary 620.85.02
userspace. It includes the GSP firmware, NVML, CUDA driver interface, NVENC,
and the graphics libraries for EGL, GBM and Vulkan. No persistent GPU daemon
is started. The driver only loads on supported NVIDIA hardware when the
matching kernel is running. Keep the previous kernel available in the boot menu
while testing a hardware upgrade.

## Build

Build Linux 7.3.5-lx9 first and keep its prepared source tree and output
directory. Download NVIDIA's 620.85.02 source tarball from the pinned URL in
`build.py`. Fetch the archives in `arch.lock` from Arch and verify their
signatures. Use a host with the kernel build tools, bsdtar and
the shared desktop libraries used by the catalog.

```sh
python packages/nvidia/build.py /path/to/pkgr /path/to/signed-catalog \
  /path/to/archives /path/to/linux-source /path/to/linux-build /path/to/output
```

The builder checks the driver version and kernel ABI of the modules before
packing them. Keep the modules and userspace release versions matched.
[NVIDIA sources and hardware support](https://github.com/NVIDIA/open-gpu-kernel-modules/tree/620.85.02)

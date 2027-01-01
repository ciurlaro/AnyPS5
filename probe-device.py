import ctypes, fcntl, os, struct
fd = os.memfd_create("x", os.MFD_ALLOW_SEALING); os.ftruncate(fd, 65536); fcntl.fcntl(fd, 1033, 2)
d = os.open("/dev/udmabuf", os.O_RDWR)
print("uid", os.getuid(), "groups", os.getgroups(), "dmabuf fd", fcntl.ioctl(d, 0x40187542, struct.pack("IIQQ", fd, 1, 0, 65536)))

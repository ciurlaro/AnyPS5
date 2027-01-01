import socket
r = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); r.bind(("127.0.0.1", 0))
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); a = r.getsockname(); b = b"x" * 1400
while True: s.sendto(b, a)

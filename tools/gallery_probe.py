import json, socket, sys
sock=socket.create_connection(('127.0.0.1',24689),timeout=10)
wire=sock.makefile('rwb',buffering=0)
print(wire.readline().decode().strip())
for command in sys.argv[1:]:
    wire.write((command+'\n').encode())
    print(wire.readline().decode().strip())

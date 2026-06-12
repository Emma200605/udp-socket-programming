import socket
import threading
import sys
import struct
import random
import time



HOST = "0.0.0.0"
BUFFER_SIZE = 1024

TYPE_CONN_REQ = 1
TYPE_CONN_RESP = 2
TYPE_DATA = 3
TYPE_ACK = 4

MY_STUDENT_ID = 2321
XOR_KEY = 0X5A3C
STU_ID = MY_STUDENT_ID^XOR_KEY

LOSS_RATE = 0.2

def log(msg):
    ns = time.time_ns()
    sec = ns // 10**9
    ns_part = f"{ns % 10**9:09d}"
    t = f"{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(sec))}.{ns_part}"
    log_content = f"[{t}] {msg}\n"
    with open('run_log.txt', 'a', encoding="utf-8") as f:
        f.write(log_content)

def pack_pkt(pkt_type, stu_id, seg, ack, window, data_len):
    return struct.pack("!B H H H H B", pkt_type, stu_id, seg, ack, window, data_len)

def unpack_pkt(data):
    return struct.unpack("!B H H H H B", data[:10])

def is_valid_student_id(recv_id):
    orig = recv_id^XOR_KEY
    return orig == MY_STUDENT_ID

def handler_client(data, addr, server_socket):
    pkt_type, stu_id, seq, ack, window, data_len = unpack_pkt(data)

    if not is_valid_student_id(stu_id):
        print(f"[{addr}] 非法学号，拒绝")
        return

    if pkt_type == TYPE_CONN_REQ:
        print(f"[{addr}] 连接建立成功")
        resp = pack_pkt(TYPE_CONN_RESP, stu_id, 0, 0, 0, 0)
        server_socket.sendto(resp, addr)

    elif pkt_type == TYPE_DATA:
        if random.random() < LOSS_RATE:
            print(f"[{addr}] 丢包 seq={seq}")
            return
        print(f"[{addr}] 收到 seq={seq}")
        ack_pkt = pack_pkt(TYPE_ACK, stu_id, 0, seq, 0, 0)
        server_socket.sendto(ack_pkt, addr)



def main():
    port = int(sys.argv[1])
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server_socket.bind(("0.0.0.0", port))
    print(f"服务器启动成功，端口: {port}")

    while True:
        data, addr = server_socket.recvfrom(BUFFER_SIZE)
        thread = threading.Thread(target=handler_client, args=(data,addr, server_socket))
        thread.start()


if __name__ == "__main__":
    main()


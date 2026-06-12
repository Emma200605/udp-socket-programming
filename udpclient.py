import socket
import sys
import struct
import time
import random

import pandas as pd

WINDOW_MAX_BYTES = 400
MAX_PACKETS = 30

BUFFER_SIZE = 1024
PKT_MIN_SIZE = 40
PKT_MAX_SIZE = 80
TIMEOUT = 0.3


TYPE_CONN_REQ = 1
TYPE_CONN_RESP = 2
TYPE_DATA = 3
TYPE_ACK = 4

MY_STUDENT_ID = 2321
XOR_KEY = 0X5A3C
STU_ID = MY_STUDENT_ID^XOR_KEY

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

def main():
    serverIP = sys.argv[1]
    serverPort = int(sys.argv[2])

    client_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    print("发起连接请求...")
    pkt = pack_pkt(TYPE_CONN_REQ, STU_ID, 0, 0, 400, 0)
    client_socket.sendto(pkt, (serverIP, serverPort))
    log(f"发送|类型={TYPE_CONN_REQ}")

    try:
        client_socket.settimeout(TIMEOUT)
        data,_ = client_socket.recvfrom(BUFFER_SIZE)
        pkt_type, _, _, _, _ , _= unpack_pkt(data)
        if pkt_type == TYPE_CONN_RESP:
           #print("✅ 连接建立成功")
            log("连接建立成功")

    except:
        log("连接失败")
        #print("❌ 连接超时")
        return

    send_base = 0  # 窗口起点：我正在等哪个包的确认
    next_seq = 0   # 下一个要发的包的编号
    pkt_buffer = []# 发出去但还没收到确认的包（窗口本体）
    byte_offset = 0# 记录总共发了多少字节，用来算 x~y
    current_timeout = TIMEOUT# 当前超时时间（会自动变）
    rtt_list = []# 存最近几次RTT，用来自动改超时
    rtt_all = [] # 全局统计用：保存全程所有RTT，不截断

    total_sent_packets = 0

    while True:

        if next_seq >= MAX_PACKETS and len(pkt_buffer) == 0:
            print("\n========== 【汇总】30 个包全部传输完成 ==========")
            loss_rate = (total_sent_packets - MAX_PACKETS) / total_sent_packets * 100
            print(f"丢包率：{loss_rate:.2f}%")

            if rtt_all:
                s = pd.Series(rtt_all)
                print(f"最大RTT：{s.max():.2f} ms")
                print(f"最小RTT：{s.min():.2f} ms")
                print(f"平均RTT：{s.mean():.2f} ms")
                print(f"RTT标准差：{s.std():.2f} ms")
            else:
                print("无RTT数据")
            break
        used_bytes = sum(p["size"] for p in pkt_buffer)
        remaining_bytes = WINDOW_MAX_BYTES - used_bytes
        # 窗口剩余空间满足最小包长，才继续发包
        if remaining_bytes >= PKT_MIN_SIZE and next_seq < MAX_PACKETS:
            size = random.randint(PKT_MIN_SIZE, min(PKT_MAX_SIZE, remaining_bytes))
            start_byte = byte_offset
            end_byte = start_byte + size
            byte_offset = end_byte

            header = pack_pkt(TYPE_DATA, STU_ID, next_seq, 0, WINDOW_MAX_BYTES, size)
            payload = header + b'x'*size
            client_socket.sendto(payload, (serverIP, serverPort))
            send_time = time.time()

            total_sent_packets += 1  # 计数

            print(f"第{next_seq}个（{start_byte}~{end_byte}字节）client端已经发送")
            log(f"发送|类型={TYPE_DATA}, 序号={next_seq}, 区间={start_byte}~{end_byte}")

            pkt_buffer.append({
                "seq": next_seq,
                "size": size,
                "start": start_byte,
                "end": end_byte,
                "time": send_time
            })
            next_seq += 1

        client_socket.settimeout(current_timeout)
        try:
            data, _ = client_socket.recvfrom(BUFFER_SIZE)
            _,_,_,ack_num,_,_ = unpack_pkt(data)

            while pkt_buffer and pkt_buffer[0]["seq"] <= ack_num:
                p = pkt_buffer.pop(0)
                rtt = (time.time()-p["time"])*1000
                rtt_list.append(rtt)
                rtt_all.append(rtt)
                if len(rtt_list) > 10:
                    rtt_list.pop(0)

                print(f"第{p['seq']}个（{p['start']}~{p['end']}字节）server端已经收到，RTT是{rtt:.1f}ms")
                log(f"接收|类型={TYPE_ACK}, 序号={p['seq']}, RTT={rtt:.1f}ms")

            send_base = ack_num+1

            if len(rtt_list) >= 3:
                avg_rtt = sum(rtt_list)/len(rtt_list)
                current_timeout = max(TIMEOUT, avg_rtt*5/1000)

        except socket.timeout:
            for p in pkt_buffer:
                print(f"重传第{p['seq']}个（{p['start']}~{p['end']}字节）数据包")
                log(f"超时|重传序号={p['seq']}")
                header =  pack_pkt(TYPE_DATA, STU_ID, p["seq"], 0, WINDOW_MAX_BYTES, p["size"])
                payload = header + b'X' * p["size"]
                client_socket.sendto(payload, (serverIP, serverPort))
                p["time"] = time.time()
                total_sent_packets += 1  # 重传也要计数

if __name__ == "__main__":
    main()

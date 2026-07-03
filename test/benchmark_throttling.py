import time

def simulate_throttling(frames_per_sec, min_interval):
    print(f"Simulating throttling with min_interval: {min_interval}s at {frames_per_sec} fps")
    last_processed = 0
    processed_count = 0
    start_time = time.time()

    for i in range(frames_per_sec):
        current = start_time + (i / frames_per_sec)

        if (current - last_processed) >= min_interval:
            processed_count += 1
            last_processed = current

    return processed_count

if __name__ == '__main__':
    res = simulate_throttling(30, 1.0)
    print(f"Processed {res} frames out of 30")

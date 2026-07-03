import time

def simulate_blocking():
    print("Simulating blocking API call delay baseline...")
    start = time.time()
    time.sleep(2.0) # mock 2s block
    end = time.time()
    print(f"Call blocked thread for {end - start:.2f} seconds")

if __name__ == '__main__':
    simulate_blocking()

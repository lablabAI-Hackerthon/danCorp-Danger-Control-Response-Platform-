import time
import sys

def mock_blocking_process():
    # Simulate a 2 second API call
    time.sleep(2)

def benchmark():
    start_time = time.time()
    mock_blocking_process()
    end_time = time.time()
    print(f"Blocking operation took: {end_time - start_time:.4f} seconds")

if __name__ == "__main__":
    benchmark()

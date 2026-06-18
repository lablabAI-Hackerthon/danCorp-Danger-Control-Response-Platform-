import time

def simulate_image_processing():
    start = time.time()
    # Simulate blocking I/O (like an API call)
    time.sleep(0.5)
    end = time.time()
    return end - start

if __name__ == "__main__":
    print("Benchmarking blocking performance...")
    times = []
    for _ in range(5):
        times.append(simulate_image_processing())

    avg_time = sum(times) / len(times)
    print(f"Average blocking time per frame: {avg_time:.4f}s")

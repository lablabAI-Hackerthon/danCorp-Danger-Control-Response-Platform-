import time
import os

os.environ["GOOGLE_API_KEY"] = "benchmark_key"

import sys
sys.modules['rclpy'] = type('MockRclpy', (), {'time': type('MockTime', (), {'Time': lambda nanoseconds: type('TimeObj', (), {'nanoseconds': nanoseconds})()})})

from test_reasoning_agent import MockNode
sys.modules['rclpy.node'] = type('MockRclpyNode', (), {'Node': MockNode})

def simulate_high_frequency_stream():
    # Throttling logic mock test without ROS spinning
    min_interval_ns = 1.0 * 1e9
    last_processed = 0

    processed_frames = 0
    skipped_frames = 0

    # Simulate 10 frames coming in at 10Hz (every 0.1s)
    current_time_ns = int(0)

    for i in range(20):
        if (current_time_ns - last_processed) >= min_interval_ns:
            processed_frames += 1
            last_processed = current_time_ns
        else:
            skipped_frames += 1

        current_time_ns += int(0.1 * 1e9)

    print(f"Frames processed: {processed_frames}")
    print(f"Frames skipped: {skipped_frames}")

if __name__ == "__main__":
    print("Benchmarking throttling effectiveness...")
    simulate_high_frequency_stream()

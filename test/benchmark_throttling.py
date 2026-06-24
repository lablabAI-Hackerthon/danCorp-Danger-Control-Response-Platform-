import time
from unittest.mock import MagicMock

class MockTimeDiff:
    def __init__(self, nano):
        self.nanoseconds = nano

def simulate_throttling(min_interval=1.0, duration=5.0, frame_rate=30):
    last_processed = 0
    frames_processed = 0
    total_frames = int(duration * frame_rate)

    start_time = time.time()
    for _ in range(total_frames):
        current_time = time.time()

        if (current_time - last_processed) >= min_interval:
            frames_processed += 1
            last_processed = current_time

        time.sleep(1.0 / frame_rate)

    print(f"Simulated {total_frames} frames over {duration}s")
    print(f"Throttling processed {frames_processed} frames (Expected ~{int(duration/min_interval)})")

if __name__ == "__main__":
    simulate_throttling()

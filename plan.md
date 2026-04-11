1. *Create `DANGCORP_PITCH.md`.*
   - Copy the project documentation and pitch narrative from `README.md` to `DANGCORP_PITCH.md` as required by the deliverables.
2. *Refactor `reasoning_agent.py`.*
   - Read Google API key from ROS 2 parameter (`google_api_key`) with fallback to env var.
   - Configure Gemini with `system_instruction` and `response_mime_type: application/json`.
   - Remove manual markdown string cleanup.
   - Implement rate limiting (1.0 Hz) in `image_callback` using ROS time (calculating nanoseconds difference).
   - Remove dead code and unnecessary imports.
3. *Refactor `action_controller.py`.*
   - Implement `sanitize_log_input` helper.
   - Validate actions against `ALLOWED_ACTIONS` (`spray`, `lock`, `cut power`, `close valve`) and log appropriately.
   - Cache the lowercase command string to optimize performance.
   - Publish a `geometry_msgs.msg.Twist` with zero velocity to `/model/security_robot/cmd_vel` to halt the robot during action execution.
4. *Refactor `cloud_reporter.py`.*
   - Implement `sanitize_log_input` helper.
   - Configure Twilio via ROS 2 parameters (`twilio_account_sid`, etc.) with env var fallbacks.
   - Implement `urllib.request` POST to Twilio for SMS alerts.
   - Add explicit logging for `JSONDecodeError` instead of passing.
5. *Refactor `behavior_tree_node.py`.*
   - Implement `CheckAnomaly` behavior that uses a random probability check to set `sensor_trigger` and returns SUCCESS/FAILURE based on it.
   - Implement `ConsultGemini` behavior to publish to `/consult_gemini_trigger` and manage `result_received` blackboard key with a timeout.
   - Implement `ExecuteContainment` behavior that unconditionally resets `sensor_trigger` to `False`.
6. *Update Unit Tests.*
   - Update `test/test_reasoning_agent.py` to use `setUp` for env vars, mock `declare_parameter`, `get_parameter`, `get_clock` in `MockNode`, and use raw JSON.
   - Create `test/test_action_controller.py` to test action dispatching, validation, case-insensitivity, and logging.
7. *Complete pre-commit steps to ensure proper testing, verification, review, and reflection are done.*
   - Run tests, check syntax, and finalize changes for submission.
8. *Submit to Github.*
   - Submit the branch with a descriptive commit message.

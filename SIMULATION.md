# Simulation Environment Strategy

The simulation is built using Gazebo Fortress (Ignition), focusing on a realistic yet low-overhead representation of a home environment.

## 1. World Setup (`house.sdf`)
The environment consists of a single-story layout defined in SDF (Simulation Description Format).
*   **Static Elements:** Walls, ground plane, and basic furniture representations.
*   **Dynamic Elements:** The security robot (a differential drive mobile base).
*   **Hazards (Visual Markers):**
    *   **Fire:** A red emissive sphere or particle emitter.
    *   **Gas Leak:** A semi-transparent green cloud model.
    *   **Weapon:** A simple model representing a threat object.

## 2. Visualizing Actions (The "Action Phase")
Since we are focusing on an MVP, physical interactions are simulated through visual cues rather than complex physics plugins.

*   **Hydro Spray (Fire Containment):**
    *   **Simulation:** When the `spray` action is triggered, the robot activates a particle emitter attached to its chassis, simulating water or foam discharge.
    *   **Visual:** Blue/White particles emitted towards the threat.

*   **Lock Doors (Intruder Containment):**
    *   **Simulation:** The system sends a command to change the material color of door models.
    *   **Visual:** Doors turn `RED` to signify they are locked and secure.

*   **Cut Power / Close Valve:**
    *   **Simulation:** These are non-visible actions in the physical world but are logged via the `CloudReporter`.
    *   **Visual:** The console output confirms "Smart Breaker Triggered" or "Valve Closed".

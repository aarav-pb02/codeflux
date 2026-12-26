"""Phase 1 display fixtures only. No agents or providers are executed."""
SIMULATED_AGENTS = [
    {'id': 'planner', 'name': 'Atlas', 'role': 'Planning', 'status': 'simulated', 'provider': 'Simulation'},
    {'id': 'builder', 'name': 'Nova', 'role': 'Implementation', 'status': 'simulated', 'provider': 'Simulation'},
    {'id': 'reviewer', 'name': 'Sage', 'role': 'Review', 'status': 'simulated', 'provider': 'Simulation'},
]

class SolverNotImplementedError(NotImplementedError):
    pass

class SelectionSolver:
    """Solver port. Implement MILP/MINLP only after constraints are formalized."""
    def solve(self, problem):
        raise SolverNotImplementedError("No solver backend configured; no optimality claim is made")
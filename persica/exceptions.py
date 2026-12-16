class NoSuchParameterException(Exception):
    pass


class AmbiguousDependencyException(Exception):
    pass


class CircularDependencyError(Exception):
    """A constructor or post-processor depends on an object still under construction."""

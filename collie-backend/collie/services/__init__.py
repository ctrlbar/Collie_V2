"""What Collie does, independent of HTTP: look up colleges, write reports, answer questions.

Services take plain Python values and return plain Python values. They know
nothing about Flask, JSON request bodies or URLs, so the same service backs
both the original endpoints and the /v1 endpoints.
"""

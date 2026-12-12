"""GNSS GUARD GNSS GUARD local defender hub.

Only third-party-heavy modules (server, serial reader, relay client) import
optional dependencies lazily so the detectors and attack engine remain
importable and unit-testable with the Python standard library.
"""

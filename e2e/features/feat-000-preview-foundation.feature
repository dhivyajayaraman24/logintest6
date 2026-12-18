Feature: FEAT-000 Preview Foundation

  @FEAT-000 @FAC-001
  Scenario: Unauthenticated callers can check preview health
    Given the backend is running
    When a caller without a session requests GET /api/health
    Then it responds with HTTP 200 and status ok

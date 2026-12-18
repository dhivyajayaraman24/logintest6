Feature: FEAT-001 Simple Employee Login

  @FEAT-001 @FAC-001
  Scenario: Enabled employees reach the same employee area
    Given two enabled employees have test-only employee credentials
    When each employee signs in through the employee sign-in form
    Then each sign-in is submitted to the application same-origin endpoint
    And each employee reaches employee home
    And both employees can use the same employee home features

  @FEAT-001 @FAC-002
  Scenario: Blank fields are corrected before sign-in
    Given a tester is on the employee sign-in page
    When the tester submits the form with blank fields
    Then the page shows field errors
    And the sign-in request is not submitted
    And the tester remains signed out

  @FEAT-001 @FAC-002
  Scenario: Malformed email is corrected before sign-in
    Given a tester is on the employee sign-in page
    When the tester submits the form with a malformed work email
    Then the page shows a field error for the work email
    And the sign-in request is not submitted
    And the tester remains signed out

  @FEAT-001 @FAC-002
  Scenario: Rejected credentials show the same generic message
    Given an enabled employee has test-only employee credentials
    When a tester tries to sign in with an unknown work email
    Then the page shows the generic sign-in error
    And the tester remains signed out
    When the tester tries to sign in with the employee work email and a wrong password
    Then the page shows the same generic sign-in error
    And the tester remains signed out

  @FEAT-001 @FAC-003
  Scenario: Displayed sample credentials open the representative employee home
    Given the test sign-in page displays sample employee credentials
    When a tester signs in with the displayed sample credentials
    Then the tester reaches employee home
    And employee home shows the representative employee details

  @FEAT-001 @FAC-004
  Scenario: Staff-created credentials work after an external reset
    Given designated staff created an employee account outside the browser
    When the employee signs in with the initial test-only credentials
    Then the employee reaches employee home
    And employee screens omit registration, password reset, role selection, and manual sign out controls
    When designated staff resets the employee account outside the browser
    And the employee starts a fresh sign-in attempt with the old password
    Then the page shows the generic sign-in error
    And the employee remains signed out
    When the employee starts a fresh sign-in attempt with the reset password
    Then the employee reaches employee home
    And employee screens omit registration, password reset, role selection, and manual sign out controls

  @FEAT-001 @FAC-005
  Scenario: Expired sessions return to sign-in and recover
    Given an employee is signed in to employee home
    When employee home receives an expired-session response
    Then the browser returns to sign-in with the expiration notice
    When the employee signs in again with valid credentials
    Then the employee reaches employee home

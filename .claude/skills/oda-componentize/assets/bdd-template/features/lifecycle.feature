@oda
Feature: ODA Component lifecycle on the ODA Canvas
  The Canvas should install, expose, secure and observe the component.
  Set the component name and ExposedAPI names below to match your deployment
  (or override via env: COMPONENT_NAME, CORE_API, METRICS_API, SECURITY_API).

  Background:
    Given the ODA Canvas has the component installed

  @lifecycle
  Scenario: The Canvas reports the component deployment as Complete
    When I read the component deployment status
    Then the deployment status should be 'Complete'

  @expose
  Scenario: The Canvas creates an ExposedAPI for the core function
    Then the core ExposedAPI should be implementation ready

  @expose
  Scenario: The Canvas creates an ExposedAPI for the management function
    Then the management ExposedAPI should be implementation ready

  @security @auth
  Scenario: The Canvas registers the component with the Keycloak identity platform
    When I read the identityConfig of the component
    Then the identity provider should be 'Keycloak'
    And the security listener should be registered

  @core
  Scenario: The core API responds
    When I GET the core API path
    Then the response status should be 200

  @management
  Scenario: The management API exposes Prometheus metrics
    When I GET the metrics path
    Then the response status should be 200

package io.amarach.connector.jsonata;

/**
 * Input variables bound from the connector's element template.
 *
 * expression: the raw JSONata expression text, pasted by the modeler
 *             at design time. Data-contract-specific; this is what
 *             changes per process, not the connector code.
 * payload:    the input to evaluate the expression against. Bound via
 *             a FEEL expression in the element template (e.g.
 *             "=odooPayload"), so this arrives already resolved to
 *             a plain object/map/list/primitive tree by the time
 *             Camunda hands it to this connector.
 */
public class JsonataConnectorRequest {

  private String expression;
  private Object payload;

  public String getExpression() {
    return expression;
  }

  public void setExpression(String expression) {
    this.expression = expression;
  }

  public Object getPayload() {
    return payload;
  }

  public void setPayload(Object payload) {
    this.payload = payload;
  }
}

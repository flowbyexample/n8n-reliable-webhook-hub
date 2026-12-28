// Fictional webhook events for the demo. "_simulate" tells the built-in demo receiver how to respond.
// The authorization values are fake and are redacted before anything is stored.
const batch = String($('Settings').first().json.demo_batch || 'A').toUpperCase();
const hdr = (id) => ({ authorization: 'Bearer demo-not-a-real-token', 'x-request-id': 'req-' + id, 'content-type': 'application/json' });
const A = [
  { id: 'evt-1001', type: 'order.created', payload: { order_id: 'ORD-501', total: 42.5, currency: 'EUR', email: 'anna@example.com' }, _simulate: 'ok' },
  { id: 'evt-1002', type: 'order.paid', payload: { order_id: 'ORD-501', amount: 42.5 }, _simulate: '429_then_ok' },
  { id: 'evt-1003', type: 'invoice.sent', payload: { invoice_id: 'INV-77', order_id: 'ORD-501' }, _simulate: '503_then_ok' },
  { id: 'evt-1004', type: 'customer.updated', payload: { customer_id: '', email: 'ben@example.com' }, _simulate: 'permanent_400' },
  { id: 'evt-1005', type: 'shipment.created', payload: { shipment_id: 'SHP-9', carrier: 'demo-post' }, _simulate: 'down_until_replay' },
  { id: 'evt-1006', type: 'order.refunded', payload: { order_id: 'ORD-498', amount: 19.99 }, _simulate: 'timeout_after_commit' },
  { id: 'evt-1001', type: 'order.created', payload: { order_id: 'ORD-501', total: 42.5, currency: 'EUR', email: 'anna@example.com' }, _simulate: 'ok' },
  { type: 'order.created', payload: { order_id: 'ORD-502' } },
  { id: 'evt-1008', type: 'Order Created!', payload: 'not an object' },
];
const B = [
  { id: 'evt-1001', type: 'order.created', payload: { order_id: 'ORD-501', total: 42.5, currency: 'EUR', email: 'anna@example.com' }, _simulate: 'ok' },
  { id: 'evt-1003', type: 'invoice.sent', payload: { invoice_id: 'INV-77', order_id: 'ORD-999' }, _simulate: 'ok' },
  { id: 'evt-1002', type: 'order.cancelled', payload: { order_id: 'ORD-501', amount: 42.5 }, _simulate: 'ok' },
  { id: 'evt-1007', type: 'order.created', payload: { order_id: 'ORD-503', total: 15, currency: 'EUR', email: 'cara@example.com' }, _simulate: 'ok' },
];
const events = batch === 'B' ? B : A;
return events.map((e, i) => ({ json: { ...e, headers: hdr(e.id || 'x' + i) } }));

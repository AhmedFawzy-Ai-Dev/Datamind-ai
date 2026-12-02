# Acme Retail — Business Policies & Data Definitions (synthetic)

> Synthetic sample knowledge base for DataMind AI demos. Not a real company.

## Refund policy
Customers may return items within **30 days** of purchase for a full refund.
Items must be unused and in original packaging. Refunds are issued to the
original payment method within 5 business days of receiving the return.

## Shipping
Standard shipping takes **5 business days**. Express shipping arrives in
**2 business days**. Orders over $100 ship free with standard shipping.

## Warranty
All Electronics include a **12 month** manufacturer warranty covering hardware
defects. Furniture carries a **5 year** structural warranty.

## Data definitions (for the retail_sales dataset)
- **order_id** — unique identifier for an order line.
- **order_date** — date the order was placed (ISO `YYYY-MM-DD`).
- **region** — sales region: North, South, East, or West.
- **category** — product category: Electronics, Furniture, or Office.
- **sales** — line revenue in USD.
- **units** — number of units sold on the line.

## Data quality notes
The sample dataset is small (12 orders) and intended for demonstrations only;
it is not representative of production volumes.

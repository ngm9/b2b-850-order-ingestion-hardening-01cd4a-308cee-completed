## Task Overview

A healthcare-supplies distributor receives purchase orders from hospital trading partners as EDI X12 850 documents, a standard electronic format one business uses to send orders to another. An integration modelled on an Oracle Integration Cloud B2B and scheduled flow collects each partner's files, turns every purchase order into a sales order in Oracle ERP Cloud, sends the partner an acknowledgment, and keeps a tracking history the support desk works from. Over the last quarter, hospital buyers, the order desk and the support desk have each raised orders and acknowledgments that do not reconcile, mostly on days when something upstream or downstream misbehaved, while every scheduled run finished without an alert. In hospital supply, a missing or doubled order means a stock-out on a ward or a disputed invoice with the partner.

## Objectives

- Keep the ERP's order book accurate.
- Make the flow resilient when the systems around it misbehave.
- Give every partner an accurate account of what happened to their orders.
- Make every order traceable and safe for support to replay.
- Surface whatever else would stop operations from running this flow unattended.

## Helpful Tips

- Think about what makes two deliveries "the same order", and what makes them different.
- Consider what the flow does in the minutes after the ERP stops cooperating, and how hard it keeps trying.
- Explore what a partner is told when only part of what they sent is usable.
- Ask what support would need to find a failed order a week later and send it again without worrying.

## How to Verify

> [!NOTE]
> The shipped tests and the tracking database are both available for checking your work.

- Deliver the same partner file again, then a corrected version of it, and compare what the ERP holds after each.
- Let the ERP fail or stop accepting the service's credentials partway through a batch, and see which orders made it and how recovery went.
- Send an interchange in which one purchase order is damaged, and read what the acknowledgment tells the partner about each order.
- Pick a failed order, find it from the tracking history alone, resubmit it twice, and check what changed.

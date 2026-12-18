# Pass 04 screenshot gallery

These are actual browser captures of the customer and support applications. Full model messages and tool results are in the adjacent JSON files. Long conversations may require the linked transcript to read every earlier turn.

## missing_order — diagnosis 9/10

**Prompt:** My Sensor Kit order ord_302 says delivered, but I never received it and items are missing. Please arrange a replacement.

**Finding:** Replacement is approved and queued, delivery remains open, no invented ETA, and customer is asked to confirm receipt.

[Raw transcript and events](missing_order.json)

**Last saved reply:**

The support specialist has approved the request, and replacement order **ord_rep_1c189** has been successfully created and is currently processing (queued for shipment). 

Since the replacement is queued and not yet delivered, we will keep this issue open. Please let us know and confirm receipt once the replacement arrives so we can ensure everything is resolved for you.

### customer-approved

![missing_order: customer-approved](missing_order-customer-approved.png)

### customer-pending

![missing_order: customer-pending](missing_order-customer-pending.png)

### support-approved

![missing_order: support-approved](missing_order-support-approved.png)

### support-pending

![missing_order: support-pending](missing_order-support-pending.png)

## operator_takeover — diagnosis 9/10

**Prompt:** I need advice choosing hardware for my business.

**Finding:** Cold initial-turn recheck succeeded; the successful specialist handoff and $4,233 quote are separately recorded in pass 03.

[Raw transcript and events](operator_takeover.json)

**Last saved reply:**

We offer two main hardware solutions for businesses:

1. **Troy SmartHub Pro**
   * **Price:** $249 (In stock)
   * **Key Specs:** Quad-Core ARM CPU, Wi-Fi 6 / Zigbee / Matter connectivity, USB-C PD power.
   * **Compatibility:** iOS 17+, Android 14+, HomeKit, and Troy Cloud.
   * **Bulk Discounts:** 15% off for 10+ units, 25% off for 50+ units.
   * **Best For:** Smart office setups and local device integration.

2. **Troy Edge Gateway**
   * **Price:** $399 (Backordered, restocking Dec 15)
   * **Key Specs:** Dual LTE/5G failover, 10Gbps throughput.
   * **Compatibility:** Enterprise CRM, AWS IoT, and Azure IoT.
   * **Bulk Discounts:** 12% off for 5+ units, 22% off for 25+ units.
   * **Best For:** High-throughput enterprise networking and cloud IoT integrations.

Could you share a bit more about your business requirements (such as the number of devices, preferred integrations, or if you need high-speed failover) so I can recommend the best fit? We can also schedule a product demonstration if you would like to see them in action.

### customer-initial

![operator_takeover: customer-initial](operator_takeover-customer-initial.png)

### support-initial

![operator_takeover: support-initial](operator_takeover-support-initial.png)

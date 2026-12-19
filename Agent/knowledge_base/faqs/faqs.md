---
document_id: customer_faqs
category: faq
policy_type: general
version: 1
status: draft
effective_date: TBD
last_updated: 2026-12-12
---

# Customer FAQs

**Document:** Customer FAQs  
**Store:** Spree Store  
**Status:** Draft — pending runtime and configuration verification  
**Purpose:** Answer common questions about using the Spree Store storefront.

---

## 1. Getting Started

### What is Spree Store?
Spree Store is an online shopping platform where customers can browse products, explore collections and categories, add products to their cart, and place orders.

### How can I browse products?
You can browse all available products through the **All Products** section. You can also explore product categories and curated collections.

### How do I search for a product?
Use the search option in the storefront header. Enter at least two characters to begin searching. Search results may include products, categories and collections.

### Can I filter and sort products?
Yes. Product listings support filters such as price range, availability and product options. Available sorting options are provided by the store and may vary.

### How can I view product details?
Select a product to open its product page. Depending on the product, the page may display its description, images, specifications, SKU, available options, price and availability.

### Can I choose a product variant?
Yes, when a product has variants. Select the available option, such as size or colour, before adding the product to your cart. Some unavailable combinations may be disabled.

### How do I know whether a product is available?
Availability is shown on the product page for the selected variant. The store's live catalogue determines whether a product can currently be purchased.

---

## 2. Customer Accounts

### Do I need an account to place an order?
No. Guest checkout is supported, so you can place an order without creating an account. You will need to provide the required customer and delivery information during checkout.

### How do I create an account?
Open the Account section and select the registration option. You will be asked to provide your first name, last name, email address and password, and to confirm your password and accept the applicable consent requirements.

### How do I log in?
Open the Account section and sign in using your registered email address and password.

### I forgot my password. What should I do?
Open the Forgot Password page and submit your registered email address. If the password-reset process is configured and the email can be delivered, you should receive instructions to reset your password.

### Can I change my account details?
Yes. The profile section supports editing your first name, last name and email address. Changing your email address requires your current password.

### Can I save multiple delivery addresses?
Yes. Authenticated customers can add, edit and delete saved addresses from the address-management section of their account.

### Can I delete a saved payment card?
The account section supports viewing saved payment cards and deleting them. Adding a card is generally handled through a supported checkout payment flow.

### Can I view my gift cards?
If gift cards are associated with your account, you can view them and their available balances in the Gift Cards section.

---

## 3. Shopping Cart

### How do I add a product to my cart?
Open the product page, select the desired variant if applicable, choose a quantity and select Add to Cart.

### Can I change the quantity of a product in my cart?
Yes. You can update the quantity using the quantity controls in the cart. The minimum quantity supported by the storefront is one.

### How do I remove a product from my cart?
Open your cart and use the remove-item control beside the product you want to remove.

### Will my cart be saved if I leave the website?
The storefront uses a persistent cart, so your cart can remain available when you return. Cart persistence is handled through the store's cart system and may depend on your browser session and account state.

### Why did my cart total change?
The cart total may change when product quantities, discounts, gift cards, shipping rates or taxes are updated. The backend recalculates the cart using the latest applicable information.

### Why can't I proceed to checkout?
Your cart must contain at least one item. Checkout may also be restricted if a product is no longer purchasable or if the backend identifies an issue that must be resolved first.

---

## 4. Checkout

### How do I place an order?
Add your selected products to the cart, open checkout, provide your customer information and delivery address, select an available delivery method, review billing and payment details, and complete the order.

### Can I use a saved address during checkout?
Yes. Signed-in customers can select an existing saved address or enter a new one.

### Can I use a different billing address?
Yes. Checkout supports using the shipping address as the billing address or entering a separate billing address.

### How do I choose a delivery method?
After you provide a valid delivery address, the store retrieves the available delivery options. Select one of the options displayed during checkout.

### Can I apply a discount or coupon code?
Checkout provides a code field that can be used for an eligible discount or coupon code. Whether a code is accepted depends on its validity and the store's configured rules.

### Can I use a gift card during checkout?
Yes. The checkout supports applying an eligible gift card code. The applicable amount is reflected in the cart total.

### Why was my coupon or gift card rejected?
A code may be rejected if it is invalid, expired, ineligible for the current purchase or otherwise restricted by the store's configuration. Check the code and its applicable conditions before trying again.

### Why is my final order total different from the product subtotal?
The final amount may include applicable discounts, shipping charges and taxes. Gift cards or store credit may also affect the amount due.

### Can I place an order without making a payment?
Some orders may not require payment if the backend calculates the amount due as zero. Otherwise, you must complete one of the payment methods offered during checkout.

---

## 5. Payments

### Which payment methods does Spree Store accept?
Available payment methods are determined by the store's current payment configuration. The checkout page displays the methods available for your order.

### Does Spree Store support cash on delivery (COD)?
COD availability has not been confirmed. It may be offered only if the store's backend has an appropriate direct payment method enabled. Check the payment options displayed during checkout.

### Can I pay using a credit or debit card?
Card payments depend on the payment gateways currently enabled and configured by the store. Check checkout for the available card-payment options.

### Are digital wallets such as Apple Pay or Google Pay supported?
The storefront contains support for certain wallet options through Stripe Express Checkout. Their availability depends on Stripe configuration, browser support and the options exposed by the payment provider.

### Why did my payment fail?
A payment may fail because of a payment-provider issue, bank rejection, incomplete authentication or another processing error. Check the message shown during checkout. If the payment was debited but the order was not confirmed, contact customer support with the relevant transaction details.

### How can I check my payment status?
Signed-in customers can view the payment status in their order history or order details. The displayed status is retrieved from the store's backend.

### Does Spree Store support EMI?
EMI availability has not been confirmed. No customer-facing EMI functionality was found in the storefront audit.

---

## 6. Orders and Delivery

### Where can I find my orders?
Sign in and open the Order History section. It displays your completed orders and provides links to their details.

### What information is available on the order details page?
The order details page can show your order number, purchased items, totals, billing and shipping addresses, payment information, fulfillment information and tracking details where available.

### How can I track my order?
Open the relevant order in your account. If a tracking URL has been provided for a shipment, you can use the tracking link to view its progress.

### Why is tracking information unavailable?
Tracking information is displayed only when the store's backend provides a tracking URL. If no tracking information is available, contact customer support for assistance.

### How are delivery charges calculated?
Delivery rates are provided by the store's backend based on the applicable fulfillment and delivery configuration. Available rates and charges are shown during checkout.

### Can I change my delivery address after placing an order?
The current storefront does not provide an option to change an order after placement. Contact customer support as soon as possible to ask whether assistance is possible. Any change is subject to order status and store-side verification.

### Can I cancel an order from my account?
The current storefront does not provide a customer-facing order-cancellation option. Refer to the Cancellation Policy and contact customer support to request assistance. A cancellation request is not a confirmation that the order has been cancelled.

### Can I reorder a previous purchase?
The current storefront does not provide a customer-facing reorder function. You can browse the catalogue again and add available products to a new cart.

---

## 7. Returns, Replacements and Refunds

### How can I return a product?
The current storefront does not provide a self-service return-request option. Return eligibility and conditions are described in the Return Policy. Contact customer support to request assistance.

### Can I request a replacement?
The current storefront does not provide a self-service replacement-request option. Check the Replacement Policy for eligibility conditions and contact customer support.

### How can I request a refund?
The current storefront does not provide a self-service refund-request option. Refund eligibility and processing conditions are described in the Refund Policy. Contact customer support for assistance.

### How long does a refund take?
Refund processing depends on the applicable refund method and the store's refund process. Refer to the Refund Policy for the store's confirmed timelines. Do not assume that a refund request or refund initiation means the amount has already been credited.

### How can I check whether my order was refunded?
The order history may display payment statuses such as Refunded or Partially Refunded when the backend provides them. If you need clarification, contact customer support.

### Where can I read the store's return, replacement, cancellation and refund rules?
You can refer to the dedicated Return Policy, Replacement Policy, Cancellation Policy and Refund Policy pages or contact customer support for clarification.

---

## 8. Store Features and Policies

### Can I save products to a wishlist?
Yes. Authenticated customers can manage wishlists through Sushi.

Sushi supports creating wishlists, viewing existing wishlists, adding products, and removing products.

Viewing wishlists is read-only. Creating a wishlist, adding products, and removing products require customer confirmation before execution.

### Can I rate or review a product?
A customer-facing product review or rating feature was not found in the current storefront.

### Does the store provide personalised product recommendations?
A personalised recommendation feature was not found in the current storefront. You can browse products using search, categories, collections and available filters.

### Where can I read the store's policies?
The storefront footer provides links to policy pages, including Shipping Policy, Privacy Policy, Returns Policy and Terms of Service. Other store policies may be available through customer support.

### How can I contact customer support?
Use the store's published support contact details.

**Support email:** [TO BE CONFIGURED]  
**Support phone:** [TO BE CONFIGURED]  
**Support hours:** [TO BE CONFIGURED]  
**Support page or contact URL:** [TO BE CONFIGURED]

### How can I request access to or deletion of my personal data?
The storefront includes a data-request confirmation flow for access and erasure requests. Follow the confirmation instructions provided through the store's official data-request process. Opening a confirmation link alone does not submit the request.

---

## 9. Important Customer-Support Guidance

- Product names, descriptions, variants, prices, discounts and availability must be checked against the live catalogue.
- Payment methods must be checked against the current checkout configuration. Do not promise a payment method based only on code-level support.
- Shipping methods, charges, delivery restrictions and tracking details must be retrieved from current backend data.
- Order status and payment status must be checked against the customer's actual order.
- Never claim that an order has been cancelled, a return has been accepted, a replacement has been arranged or a refund has been issued unless the relevant operation has been verified.
- For cancellation, return, replacement and refund requests, direct customers to the applicable policy and support channel.
- Never ask customers to share passwords, one-time passwords (OTPs), full card numbers or other sensitive authentication information in chat.
- If information is unavailable or cannot be verified, explain that clearly and direct the customer to customer support.

---

**Document maintenance**

This FAQ describes the customer-facing storefront functionality identified during a source-code audit. Features that depend on backend configuration must be verified against the live store before being presented as available. Update this document whenever storefront functionality or store policies change.
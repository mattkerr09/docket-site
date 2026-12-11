# Check Engine SEO Holiday offer

## What the Black Friday pages showed

The published HTML in `29814d7e92` on November 25 and `e015fcb4a7` on November 30 shows the offer at both ends of the period. `e70dd1477f` still had it on December 2. `b24c327533` switched to $39 on December 3.

| Page | Black Friday placement and copy |
| --- | --- |
| Home | The hero price card said “Black Friday sale: $19.99 once through December 2. Then $39.” It put the price above the main Buy button on phones, with “Send myself the link” below Buy. Desktop visitors could also try the app from the card. The card described the free result and the fixes that came with buying. The sale price appeared again in the cost comparisons. |
| Pricing | The same sale line and the Buy button followed the opening one-payment pitch. Free downloads, the refund, and the currency note were close by. Farther down, a paragraph explained when the sale ended. |
| Download | The free installer links came first in the numbered steps. Step two put the same dated sale price at Buy, alongside a sample report. The next step told buyers to paste the key to open the full report and fix plan. |

On November 30, `526e2650f5` and `7119c15918` moved Check Engine checkout links to the site's `/buy/?src=…` path. Earlier links went through the hub's counted `/buy/docket` path. The pages already loaded the hub snippet. They said Buy applied the deal automatically. The home page mounted a separate script for the sale bar. The archived HTML establishes the wording and deadline above, but it does not establish the countdown text served by that script on each day.

## What changed and why

- Home, pricing and download put “50% off, $19.50 until December 31” next to the main Buy button. A live countdown uses the existing sale schedule and names midnight Eastern. The offer has a fixed place in the page beside Buy. It falls back to the usual price outside a sale.
- Home keeps the phone send link and the free downloads. Pricing says what the one-time payment buys. The download page puts the Pro offer near the top and keeps the install, buy and key steps in order.
- The installer handoff and the free-user view of thank-you explain that Pro shows every fix, gives you code to paste, and exports a PDF report. The thank-you page hides the Check Engine offer when the purchase succeeded or a key arrived.
- Pages with existing download and Buy links show the offer at a Buy action. Host guides that had a download without a checkout now have tagged Buy buttons. Check Engine Buy links still lead through `/buy/`, and the bundle and sister-app links still go through their existing counted hub routes. The installer handoff now loads the same hub snippet.
- The local hub source applies the Holiday code to the three bundle cart lines, which total $107 before a code. That makes the bundle's Holiday total $53.50. The Check Engine price comes from the shared $39 price and the existing 50% schedule. The checkout endpoints, code, and schedule were kept as recorded.

The Buy counts in the brief cover all apps. They do not establish what drove the change or how many purchases came from Check Engine SEO. This work was checked offline, so sales lift and the live checkout were not measured.

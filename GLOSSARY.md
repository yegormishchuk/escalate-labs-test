# Multi-broker trade ledger

Trade records from multiple broker exports and realized profit and loss per ticker.

## Language

**Trade**:
A purchase or sale of a specified quantity of an instrument at a given price through one broker.

**Duplicate**:
A **Trade** with the same broker, ticker, side, quantity and price as a previously kept trade, executed no more than one second apart. Currency and fee are excluded from duplicate identification.

**Open quantity**:
The purchased quantity of an instrument that has not yet been matched to sales. The unmatched portion of a sale does not create a negative holding and is not covered by future purchases.

**Trade fee**:
The commission for an individual **Trade**, expressed in the trade currency or its USD equivalent.

**Ticker fees**:
The total commissions in USD for all kept **Trade** records for one ticker, including purchases with an **Open quantity** and sales exceeding available holdings.

// Power Query (M) Script: Dunnhumby Effective Net Unit Price & Stockout Filter
// Computes realized net unit price after coupon discounts, removes stockouts / returns,
// and aggregates store-week-subcategory demand for log-log elasticity modeling.

let
    // 1. Load Dunnhumby transaction_data.csv and product.csv (update folder path if moved)
    TransRaw = Csv.Document(
        File.Contents("data/raw/transaction_data.csv"),
        [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]
    ),
    TransHeaders = Table.PromoteHeaders(TransRaw, [PromoteAllScalars=true]),
    TransTyped = Table.TransformColumnTypes(TransHeaders, {
        {"HOUSEHOLD_KEY", Int64.Type},
        {"BASKET_ID", Int64.Type},
        {"STORE_ID", Int64.Type},
        {"PRODUCT_ID", Int64.Type},
        {"WEEK_NO", Int64.Type},
        {"QUANTITY", Int64.Type},
        {"SALES_VALUE", type number},
        {"COUPON_DISC", type number},
        {"RETAIL_DISC", type number}
    }),

    ProdRaw = Csv.Document(
        File.Contents("data/raw/product.csv"),
        [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]
    ),
    ProdHeaders = Table.PromoteHeaders(ProdRaw, [PromoteAllScalars=true]),
    ProdTyped = Table.TransformColumnTypes(ProdHeaders, {
        {"PRODUCT_ID", Int64.Type},
        {"DEPARTMENT", type text},
        {"COMMODITY_DESC", type text},
        {"SUB_COMMODITY_DESC", type text}
    }),

    // 2. Filter out stockouts, zero-quantity records, and non-positive net spend
    FilterStockouts = Table.SelectRows(TransTyped, each [QUANTITY] > 0 and ([SALES_VALUE] - [COUPON_DISC]) > 0),

    // 3. Compute Effective Realized Net Spend & Net Unit Price
    AddNetSpend = Table.AddColumn(
        FilterStockouts,
        "NET_SPEND",
        each [SALES_VALUE] - [COUPON_DISC],
        type number
    ),
    AddNetUnitPrice = Table.AddColumn(
        AddNetSpend,
        "NET_UNIT_PRICE",
        each ([SALES_VALUE] - [COUPON_DISC]) / [QUANTITY],
        type number
    ),

    // 4. Join Product Hierarchy
    JoinProduct = Table.NestedJoin(
        AddNetUnitPrice, {"PRODUCT_ID"},
        ProdTyped, {"PRODUCT_ID"},
        "ProductMeta", JoinKind.Inner
    ),
    ExpandProduct = Table.ExpandTableColumn(
        JoinProduct, "ProductMeta",
        {"DEPARTMENT", "COMMODITY_DESC", "SUB_COMMODITY_DESC"}
    ),

    // 5. Aggregate to Store-Week-Subcategory level for Log-Log Regression
    GroupedStoreWeek = Table.Group(
        ExpandProduct,
        {"STORE_ID", "WEEK_NO", "SUB_COMMODITY_DESC"},
        {
            {"TOTAL_QTY", each List.Sum([QUANTITY]), Int64.Type},
            {"TOTAL_NET_SPEND", each List.Sum([NET_SPEND]), type number},
            {"AVG_NET_UNIT_PRICE", each List.Sum([NET_SPEND]) / List.Sum([QUANTITY]), type number},
            {"BASKET_COUNT", each Table.RowCount(_), Int64.Type}
        }
    ),

    // 6. Add Log-Transformed Features (ln(Q) and ln(P))
    AddLnQ = Table.AddColumn(GroupedStoreWeek, "LN_QTY", each Number.Ln([TOTAL_QTY]), type number),
    AddLnP = Table.AddColumn(AddLnQ, "LN_PRICE", each Number.Ln([AVG_NET_UNIT_PRICE]), type number)
in
    AddLnP

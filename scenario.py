SCENARIOS = {
    "wholesale_arbitrage": {
        "id": "wholesale_arbitrage",
        "title": "Wholesale Arbitrage & Case Cost",
        "default_role": "wholesaler",
        "prompt": "Compare 750ml case economics for Sassicaia 2020 against the uploaded PDF allocation sheet and flag duty/FX caveats.",
    },
    "reseller_spread": {
        "id": "reseller_spread",
        "title": "Reseller Spread & Liquidity",
        "default_role": "reseller",
        "prompt": "Where is the bid-ask spread widest across merchant, exchange, and auction quotes for Barolo Monfortino 2015?",
    },
    "retailer_shelf_check": {
        "id": "retailer_shelf_check",
        "title": "Retailer Shelf & Competitor Check",
        "default_role": "retailer",
        "prompt": "Benchmark our PDF shelf prices against market comps and list any SKUs priced above median.",
    },
    "pdf_terms_extraction": {
        "id": "pdf_terms_extraction",
        "title": "PDF MOQ, Warehouse & Payment Terms",
        "default_role": "wholesaler",
        "prompt": "Extract minimum order quantities, bonded warehouse locations, lead times, and payment terms from the PDF.",
    },
}

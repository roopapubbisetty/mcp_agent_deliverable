from mcp.server import MCPServer


HOST = "127.0.0.1"
PORT = 8000
MCP_URL = f"http://{HOST}:{PORT}/mcp"


mcp = MCPServer(
    "AI Shopping Server",
    instructions=(
        "Shopping MCP server providing product search, "
        "product details, and product comparison tools."
    ),
)


PRODUCTS = [
    {
        "id": "P001",
        "name": "Dell Inspiron 15",
        "category": "laptop",
        "brand": "Dell",
        "price": 54999,
        "rating": 4.3,
        "specifications": (
            "Intel Core i5, 16GB RAM, 512GB SSD, "
            "15.6-inch display"
        ),
    },
    {
        "id": "P002",
        "name": "HP Pavilion 14",
        "category": "laptop",
        "brand": "HP",
        "price": 59999,
        "rating": 4.4,
        "specifications": (
            "Intel Core i5, 16GB RAM, 512GB SSD, "
            "14-inch display"
        ),
    },
    {
        "id": "P003",
        "name": "Lenovo IdeaPad Slim 5",
        "category": "laptop",
        "brand": "Lenovo",
        "price": 62999,
        "rating": 4.5,
        "specifications": (
            "AMD Ryzen 7, 16GB RAM, 512GB SSD, "
            "15.6-inch display"
        ),
    },
    {
        "id": "P004",
        "name": "iPhone 16",
        "category": "smartphone",
        "brand": "Apple",
        "price": 69999,
        "rating": 4.7,
        "specifications": (
            "A18 chip, 8GB RAM, 128GB storage, "
            "6.1-inch display"
        ),
    },
    {
        "id": "P005",
        "name": "Samsung Galaxy S25",
        "category": "smartphone",
        "brand": "Samsung",
        "price": 74999,
        "rating": 4.6,
        "specifications": (
            "Snapdragon processor, 12GB RAM, "
            "256GB storage, 6.2-inch display"
        ),
    },
    {
        "id": "P006",
        "name": "OnePlus 13",
        "category": "smartphone",
        "brand": "OnePlus",
        "price": 64999,
        "rating": 4.5,
        "specifications": (
            "Snapdragon processor, 12GB RAM, "
            "256GB storage, 6.82-inch display"
        ),
    },
]


@mcp.tool()
def search_products(
    query: str = "",
    category: str = "",
    max_price: float = 0,
) -> list[dict]:
    """
    Search products by keyword, category, and maximum price.
    Use this when the user wants to find products.
    """

    query_lower = query.strip().lower()
    category_lower = category.strip().lower()

    results = []

    for product in PRODUCTS:
        searchable_text = (
            f"{product['name']} "
            f"{product['brand']} "
            f"{product['category']} "
            f"{product['specifications']}"
        ).lower()

        if query_lower and query_lower not in searchable_text:
            continue

        if (
            category_lower
            and product["category"].lower() != category_lower
        ):
            continue

        if max_price > 0 and product["price"] > max_price:
            continue

        results.append(product)

    return results


@mcp.tool()
def get_product_details(product_name: str) -> dict:
    """
    Get complete details about a specific product.
    """

    search_name = product_name.strip().lower()

    for product in PRODUCTS:
        if (
            search_name in product["name"].lower()
            or product["name"].lower() in search_name
        ):
            return product

    return {
        "error": f"Product '{product_name}' was not found."
    }


@mcp.tool()
def compare_products(
    product1: str,
    product2: str,
) -> dict:
    """
    Compare two products.
    """

    p1 = get_product_details(product1)
    p2 = get_product_details(product2)

    if "error" in p1:
        return p1

    if "error" in p2:
        return p2

    if p1["rating"] > p2["rating"]:
        higher_rated = p1["name"]
    elif p2["rating"] > p1["rating"]:
        higher_rated = p2["name"]
    else:
        higher_rated = "Both products have the same rating"

    return {
        "product1": p1,
        "product2": p2,
        "price_difference": abs(
            p1["price"] - p2["price"]
        ),
        "higher_rated_product": higher_rated,
    }


if __name__ == "__main__":
    print("=" * 60)
    print("       AI SHOPPING MCP SERVER")
    print("=" * 60)
    print(f"Host : {HOST}")
    print(f"Port : {PORT}")
    print(f"MCP  : {MCP_URL}")
    print("=" * 60)

    mcp.run(
        transport="streamable-http",
        host=HOST,
        port=PORT,
    )
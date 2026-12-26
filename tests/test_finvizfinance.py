def main() -> None:
    from finvizfinance.quote import finvizfinance

    stock = finvizfinance("tsla")
    fundament = stock.ticker_fundament()

    print(fundament)


if __name__ == "__main__":
    main()

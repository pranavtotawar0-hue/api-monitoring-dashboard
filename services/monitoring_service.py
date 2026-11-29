
from monitor import check_endpoint, generate_summary
from database.db import save_monitoring_result


def monitor_multiple_apis(urls):
    results = []

    for url in urls:
        result = check_endpoint(str(url))

        # Save monitoring result in SQLite
        save_monitoring_result(str(url), result)

        results.append(result)

    summary = generate_summary(results)

    return {
        "summary": summary,
        "results": results
    }

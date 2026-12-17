from concurrent.futures import ThreadPoolExecutor

from database import db
from monitor import check_endpoint, generate_summary
from services.alert_service import evaluate_alerts

# Checks spend nearly all their time waiting for the network, so threads let
# them wait side by side: 10 slow URLs take about as long as 1.
MAX_PARALLEL_CHECKS = 10


def monitor_multiple_apis(urls):
    """Check a list of URLs once, save every result, and summarise them."""
    with ThreadPoolExecutor(max_workers=MAX_PARALLEL_CHECKS) as pool:
        # pool.map keeps the results in the same order as the URLs
        results = list(pool.map(_check_and_save, [str(url) for url in urls]))

    return {
        "summary": generate_summary(results),
        "results": results
    }


def _check_and_save(url):
    result = check_endpoint(url)
    db.save_monitoring_result(url, result)
    return result


def check_registered_endpoint(endpoint):
    """Check one registered endpoint with its own limits, then update alerts."""
    result = check_endpoint(endpoint["url"], endpoint["latency_threshold_ms"])
    db.save_monitoring_result(endpoint["url"], result)
    evaluate_alerts(endpoint)
    return result

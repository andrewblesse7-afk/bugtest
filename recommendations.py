HTTP_HINTS = {
    400: "Check request parameters.", 401: "Check authentication credentials.",
    403: "Check permissions.", 404: "Check the endpoint URL.",
    405: "Check the HTTP method.", 408: "Check timeout settings.",
    429: "Check rate limits.", 500: "Check backend logs.",
    502: "Check gateway configuration.", 503: "Check server availability.",
    504: "Check gateway timeout settings.",
}
HINTS = {
    "Unexpected HTTP Status": "Check the expected API behaviour.",
    "Client Error": "Review the request parameters and permissions.",
    "Server Error": "Review backend logs and service health.",
    "Timeout": "Check connectivity and server load.",
    "Connection Error": "Check the address and network connection.",
    "Malformed JSON": "Check the response format.",
    "Slow Response": "Investigate server performance.",
}


def suggestions(problems, status):
    advice = [HINTS[p] for p in problems]
    if "Unexpected HTTP Status" in problems and status in HTTP_HINTS:
        advice.append(HTTP_HINTS[status])
    return " ".join(advice)

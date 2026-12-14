# Django's Arabic locale ships without digit grouping; operations numbers read
# better as 101,425 and 85.9 (the usual style in Saudi business reports).
DECIMAL_SEPARATOR = "."
THOUSAND_SEPARATOR = ","
NUMBER_GROUPING = 3

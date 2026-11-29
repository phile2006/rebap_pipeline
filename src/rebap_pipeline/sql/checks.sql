SELECT datum, COUNT(*) AS quarter_hours
FROM rebap_raw
GROUP BY datum
HAVING COUNT(*) <> 96
ORDER BY datum;
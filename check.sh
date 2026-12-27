sum=$(( $(cat a.txt) + $(cat b.txt) ))
echo "a + b = $sum, limit 3"
[ "$sum" -le 3 ]

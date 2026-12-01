
error() {
	echo "FAILED: $@"
	exit 1
}

echo "Checking invalid milestone strings..."
for m in "m" "n" "N" "m0" "n0" "N0" "M" "M1.0" "M.0"
do
	create-release.sh --check ${m} V1.2.3
	[[ $? -gt 0 ]] || error ${m}
done

echo "Checking valid milestone strings..."
for n in 0 1 10 101
do
	create-release.sh --check M${n} V1.2.3
	[[ $? -eq 0 ]] || error M${n}
done


echo "Checking invalid version strings..."
for v in "V" "v" "a" "A"
do
	for v1 in "" "." "1" "100" "a" "A"
	do
		for v2 in "" "." "2" "200" "b" "B"
		do
			for v3 in "" "." "3" "300" "c" "C"
			do
				create-release.sh --check M10 ${v}${v1}${v2}${v3}
				[[ $? -gt 0 ]] || error M10 ${v}${v1}${v2}${v3}
			done
		done
	done
done

echo "Checking valid version strings..."
for v in "V"
do
	for v1 in "1." "100."
	do
		for v2 in "2." "200."
		do
			for v3 in "3" "300"
			do
				create-release.sh --check M10 ${v}${v1}${v2}${v3}
				[[ $? -eq 0 ]] || error M10 ${v}${v1}${v2}${v3}
			done
		done
	done
done

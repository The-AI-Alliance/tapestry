
#---------------------------------------------------------------------------
# "Common" utilities shared by the scripts here.
#---------------------------------------------------------------------------

DIR=$(dirname $0)
source $DIR/console-colors.sh

# The logging functions error, warning, warn, info, note, and tip print
# an optional message with a label or read and print multiple lines from
# stdin (i.e., a "here" document) or print nothing if neither is provided!
# They can also optional print help and they can can optionally exit; these
# last two options are primarily intended for use with error. Using "func" for
# any of these functions:
#
# Usage: func [--exit N | --no-exit] [--help] [--] [-n] [echo-options] [arguments]
# Where:
#   --exit N      Exit with status code N. For error, the default is "--exit 1".
#                 Use "--no-exit" to override this for error calls.
#   --no-exit     Don't exit. Redundant for the non-error functions.
#   --help        Show the help after printing the messages.
#                 Assumes a "help" function is defined!
#   --            After printing an the optional message, read lines from stdin
#                 (like a "here" document) and print them.
#   -n            Pass the -n argument to "echo" so it doesn't print a newline.
#                 This is IGNORED for any lines read from stdin for the "--" option.
#   --start S     For each line, print "S" at the beginning, e.g., a color formatting value.
#   --end E       For each line, print "E" at the end, e.g., a color formatting value.
#   arguments     Zero or more strings to print on a single line. If none are
#                 provided, nothing is printed. If "--" is also not used,
#                 the function prints nothing, unless --help is used.
#
# Use of "--help" assumes that a "help" function is defined in scope!

print_content() {
	LABEL="$1"
	shift
	EXIT=false
	SHOW_HELP=false
	READ_STDIN=false
	START=
	END=
	let EXIT_CODE=0
	strings=()
	no_new_line=
	while [[ $# -gt 0 ]]
	do
		case $1 in
		--exit)
			EXIT=true
			shift
			let EXIT_CODE=$1
			;;
		--no-exit)
			EXIT=false
			;;
		--start)
			shift
			START=$1
			;;
		--end)
			shift
			END=$1
			;;
		--help)
			SHOW_HELP=true
			;;
		--)
			READ_STDIN=true
			;;
		-n)
			no_new_line=$1
			;;
		*)
			strings+=("$1")
			;;
		esac
		shift
	done

	[[ ${#strings[@]} -gt 0 ]] && echo $no_new_line "$LABEL ${START}${strings[@]}${END}"
	$READ_STDIN && while read line
	do
		echo "$LABEL ${START}$line${END}"
	done
	if $SHOW_HELP
	then
		echo "$LABEL"
		echo "$LABEL Command Help:"
		help | while read line
		do
			echo "$LABEL   $line"
		done
		echo "$LABEL"
	fi
	$EXIT && exit $EXIT_CODE
	return 0
}

error() {
	print_content "$ERROR_LABEL" --exit 1 "$@"
}

warning() {
	print_content "$WARNING_LABEL" "$@"
}
warn() {
	print_content "$WARNING_LABEL" "$@"
}

info() {
	print_content "$INFO_LABEL" "$@"
}

note() {
	print_content "$NOTE_LABEL" "$@"
}

tip() {
	print_content "$TIP_LABEL"  "$@"
}

# Specifically for printing a line of code with highlighting.
code() {
	print_content "$CODE_LABEL" --start "${CODE}" --end "${_END}" "$@"
}

if [[ -n $TEST_LOGGING ]]
then
	help() {
		echo "Help!"
	}

	error --no-exit "A single line error, with --no-exit"
	error --no-exit  A single line error, with --no-exit # Doesn't print the last --no-exit!
	error --no-exit "A single line error, with --no-exit and --help" --help
	error --no-exit          # no output!
	error --no-exit --help   # Just prints help

	cat <<EOF | error --help --no-exit "A multi-line error with a title" --
		1. The first line.
		2. The second line.
		3. The third line.
EOF

	warning "A single line warning, using 'warning'"
	warning  A single line warning, using 'warning'
	warning  A single line warning, using 'warning' --help
	warning  # no output!

	cat <<EOF | warning "A multi-line warning with a title" --
		1. The first line.
		2. The second line.
		3. The third line.
EOF

	warn "A single line warning, using 'warn'"
	warn  A single line warning, using 'warn'
	warn  # no output!

	cat <<EOF | warn "A multi-line warn with a title" --
		1. The first line.
		2. The second line.
		3. The third line.
EOF

	info "A single line info"
	info  A single line info
	info  A single line info --help
	info  # no output!

	cat <<EOF | info "A multi-line info with a title" --
		1. The first line.
		2. The second line.
		3. The third line.
EOF

	tip "A single line tip"
	tip  A single line tip
	tip  # no output!

	cat <<EOF | tip "A multi-line tip with a title" --
		1. The first line.
		2. The second line.
		3. The third line.
EOF

	code "A single line of code"
	code  A single line of code
	code  # no output!

	cat <<EOF | code "A multi-line code block with a title" --
		ls -al foobar
		git status
EOF
fi

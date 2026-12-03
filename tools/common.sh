
#---------------------------------------------------------------------------
# "Common" utilities shared by the scripts here.
#---------------------------------------------------------------------------

script=$0

print_content() {
	LABEL="$1"
	shift
	READ_STDIN=$1
	shift
	[[ $# -gt 0 ]] && echo "$LABEL $@"
	$READ_STDIN && while read line
	do
		echo "$LABEL   $line"
	done
}

# Print an error message, optional help, and optionally exit.
# Usage: error [--no-exit] [--show-help] [--] [arguments]
# Where:
#   --no-exit     Don't exit. By default, it exists with status code 1.
#   --show-help   Show the help after printing the error messages.
#   --            After printing an error message with the optional arguments,
#                 Read lines from stdin (like a "here" document) and print them.
#   arguments     Zero or more arguments to print to a single line. If non are
#                 provided, this message is not printed. If "--" is also not used,
#                 the program just exits without a message (unless --no-exit is used).
#
# Assumes that a help function is available!
error() {
	NO_EXIT=false
	SHOW_HELP=false
	READ_STDIN=false
	args=()
	for arg in "$@"
	do
		case $arg in
		--no-exit)
			NO_EXIT=true
			;;
		--show-help)
			SHOW_HELP=true
			;;
		--)
			READ_STDIN=true
			;;
		*)
			args+=("$arg")
			;;
		esac
	done

	print_content "ERROR:  " $READ_STDIN "${args[@]}"

	$NO_EXIT && return 0
	$SHOW_HELP || exit 1
	echo
	echo "Help:"
	help
	exit 1
}

# For the "non-error" messages, 'warn', 'warning', 'info', and 'tip', print
# one or more messages with a corresponding label (i.e., 'WARNING', ...)
# Using 'warning' as an example:
# Usage: warning [--] [arguments]
# Where:
#   --            After printing an error message with the optional arguments,
#                 Read lines from stdin (like a "here" document) and print them.
#   arguments     Zero or more arguments to print to a single line. If non are
#                 provided, this message is not printed. If "--" is also not used,
#                 then nothing is done!

non_error() {
	LABEL="$1"
	shift
	READ_STDIN=false
	args=()
	for arg in "$@"
	do
		case $arg in
		--)
			READ_STDIN=true
			;;
		*)
			args+=("$arg")
			;;
		esac
	done
	print_content "$LABEL" $READ_STDIN "${args[@]}"
	return 0
}

warning() {
	non_error "WARNING:" "$@"
}
warn() {
	non_error "WARNING:" "$@"
}

info() {
	non_error "INFO:   " "$@"
}

tip() {
	non_error "TIP:    "  "$@"
}

help() {
	info "Help!"
}

if [[ -n $TEST ]]
then
	error --no-exit "A single line error, with --no-exit"
	error --no-exit  A single line error, with --no-exit # Doesn't print the last --no-exit!
	error --no-exit  # no output!

	cat <<EOF | error --show-help --no-exit "A multi-line error with a title" --
		1. The first line.
		2. The second line.
		3. The third line.
EOF

	warning "A single line warning, using 'warning'"
	warning  A single line warning, using 'warning'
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
fi

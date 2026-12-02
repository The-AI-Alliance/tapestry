#!/usr/bin/env zsh
#---------------------------------------------------------------------------
# Creates a new release in the GitHub repo.
#---------------------------------------------------------------------------

script=$0

help() {
	cat << EOF
Create a new release in the GitHub repo.

Usage: $script [-h|--help] [-n|--noop] [-v|--verbose] milestone version

Where the arguments are the following:
-h | --help            Print this message and exit
-n | --noop            Just print the *destructive* steps but don't execute them.
-v | --verbose         Print more details about the processing steps.
-c | --check           Just check that the milestone and version strings are valid.
                       If so, print a message and exit with status 0.
                       If not, print an error message and exit with status 1.
milestone              The release milestone, of the form "Mn", where "n" = 0, 1, ...
version                The version string, of the form "VX.Y.Z".

If one or both of the milestone and version arguments aren't provided, you will be
prompted for them.
EOF
}

error() {
	NO_EXIT=false
	SHOW_HELP=false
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
		*)
			args+=("$arg")
			;;
		esac
	done
	echo "ERROR: ${args[@]}"
	$NO_EXIT && return 0
	$SHOW_HELP || exit 1
	echo
	echo "Help:"
	help
	exit 1
}

info() {
	echo "INFO:  $@"
}

milestone=
version=
CHECK=false
: ${VERBOSE=}
while [[ $# -gt 0 ]]
do
	case $1 in
		-h|--h*)
			help
			exit 0
			;;
		-n|--n*)
			NOOP=echo
			;;
		-v|--v*)
			VERBOSE=echo
			;;
		-c|--check)
			CHECK=true
			;;
		-*)
			error "Unrecognized option: $1"
			;;
		*)
			if [[ -z $milestone ]]
			then
				milestone=$1
			elif [[ -z $version ]]
			then
				version=$1
			else
				error "Too many arguments ($@). The milestone ($milestone) and version ($version) have already been specified!"
			fi
			;;
	esac
	shift
done

if [[ -z $milestone ]]
then
	echo "Enter the milestone (e.g., M2): "
	read milestone
fi

if [[ -z $version ]]
then
	echo "Enter the version (e.g., V1.2.3): "
	read version
fi

arg_errors=()
[[ $milestone =~ ^M[0-9]+$ ]] || arg_errors+=("The milestone argument ($milestone) must be of the form Mn.")
[[ $version =~ ^V[0-9]+[.][0-9]+[.][0-9]+$ ]] || arg_errors+=("The version argument ($version) must be of the form Vm.n.o.")

if [[ ${#arg_errors} -gt 0 ]]
then
	for err in $arg_errors
	do
		error --no-exit "$err"
	done
	show_help=--show-help
	$CHECK && show_help=
	error $show_help
elif $CHECK
then
	info "Milestone value ($milestone) and version value ($version) are valid." && exit 0
fi

release_branch="releases/$milestone"

# Ensure that the the corresponding .github/workflows/changelog-{patch,new}-Mn.yml
# file exists. If not, create it from the corresponding tools/changelog-{patch,new}-milestone.yml.template
# file.

milestone_errors=()
for yaml in .github/workflows/{changelog,codeql}.yml
do
	grep -q $release_branch $yaml
	[[ $? -ne 0 ]] && milestone_errors+=($yaml)
done

if [[ ${#milestone_errors} -gt 0 ]]
then
	error --no-exit "$release_branch not found in one or more YAML files."
	error --no-exit "Edit the following files, commit the changes, and then rerun $script:"
	for yaml in $milestone_errors
	do
		error --no-exit "$yaml:"
		grep -n "release-branch" $yaml | while read line
		do
			error --no-exit "  $line"
		done
	done
	exit 1
fi

# Check if the release branch already exists (e.g., we are patching a release...),
# either locally or in the remote repo. If not, create it.

git show-ref --verify --quiet refs/heads/$release_branch
if [[ $? -eq 0 ]]
then
	info "Local release branch '$release_branch' already exists."
	$NOOP git checkout $release_branch
else
	git ls-remote --exit-code --heads git@github.com:The-AI-Alliance/tapestry.git refs/heads/$release_branch > /dev/null
	if [[ $? -eq 2 ]]
	then
		info "Release branch '$release_branch' needs to be created."
		main_branch=$(git rev-parse --abbrev-ref HEAD)
		[[ $main_branch != main ]] && info "Check out the 'main' branch, then rerun $script, so that the new release branch '$release_branch' is created from 'main'."
		$NOOP git checkout -b $release_branch
	else
		info "Release branch '$release_branch' already exists."
		$NOOP git checkout $release_branch
	fi
fi

# Are we now on the release branch (sanity check)?

if [[ -z $NOOP ]]
then
	release_branch2=$(git rev-parse --abbrev-ref HEAD)
	[[ $release_branch2 != $release_branch ]] && error "BUG: We should be on the $release_branch branch, but we are on $release_branch2 instead!!"
fi

# Push upstream, which should trigger workflows associated with releases.

$NOOP git push --set-upstream origin $release_branch
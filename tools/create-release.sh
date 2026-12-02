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

tip() {
	echo "TIP:   $@"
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
			NOOP=info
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
[[ $milestone =~ ^M[0-9]+$ ]] || arg_errors+=("The milestone argument ($milestone) must be of the form Mn, where n is a nonnegative integer.")
[[ $version =~ ^V[0-9]+[.][0-9]+[.][0-9]+$ ]] || arg_errors+=("The version argument ($version) must be of the form Vi.j.k, where i, j, and k are nonnegative integers.")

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
release_tag="$milestone-$version"

info "Checking if the release branch already exists (e.g., we are patching a release...),"
info "either a local or remote branch. If so, check it out; if not, create it."

create_branch=false

git show-ref --verify --quiet refs/heads/$release_branch
if [[ $? -ne 0 ]]
then
	git ls-remote --exit-code --heads git@github.com:The-AI-Alliance/tapestry.git refs/heads/$release_branch > /dev/null
	if [[ $? -eq 2 ]]
	then
		create_branch=true
	fi
fi

if $create_branch
then
	info "Release branch '$release_branch' needs to be created."
	info "First, we will make sure we are starting on the 'main' branch."
	# If creating, we must start on main:
	main_branch=$(git rev-parse --abbrev-ref HEAD)
	[[ $main_branch != main ]] && info "Switching to main..." && $NOOP git checkout main
	$NOOP git checkout -b $release_branch
else
	info "Release branch '$release_branch' already exists."
	$NOOP git checkout $release_branch
fi

# Are we now on the release branch (sanity check)?

if [[ -z $NOOP ]]
then
	release_branch2=$(git rev-parse --abbrev-ref HEAD)
	[[ $release_branch2 != $release_branch ]] && error "BUG: We should be on the $release_branch branch, but we are on $release_branch2 instead!!"
else
	info "Now working on the $release_branch branch."
fi

info "Tag the release branch. Use --force in case we tried once before, had to fix bugs,"
info "and are now trying again."

$NOOP git tag --force $release_tag

info "Push upstream, which may trigger workflows associated with releases."

$NOOP git push --set-upstream origin $release_branch
$NOOP git push --tags

info "Now opening the actions page and confirm that any actions invoked complete successfully."
tip  "If 'open https://github.com/The-AI-Alliance/tapestry/actions' doesn't work on your system,"
tip  "try using ⌘-click or ^-click on the URL or copy and paste it into a browser window."
info "Hit ENTER to continue..."
read discard
echo

$NOOP open https://github.com/The-AI-Alliance/tapestry/actions

echo
read -q "REPLY?Did all actions complete successfully? [y/n] "
if [[ $REPLY != 'y' ]]
then
	echo
	error "Look at the action details and fix any problems found, then run $script again."
	exit 1
fi
echo
info "Now using the GitHub CLI tool 'gh' to create a release."

command -v gh > /dev/null
if [[ $? -ne 0 ]]
then
	error --no-exit "The GitHub CLI tool 'gh' was not found. Do this instead:"
	error --no-exit "1. Open https://github.com/The-AI-Alliance/tapestry/releases/new"
	error --no-exit "2. Use the 'Tag: Select tag' menu to select $release_tag."
	error --no-exit "3. Use the 'Target: ...' menu to select $release_branch."
	error --no-exit "4. Enter '$release_tag' for the title and any other wording you prefer."
	error --no-exit "5. Click the 'Generate release notes' button."
	error --no-exit "6. Click the 'Publish release' button."
	exit 0
fi

notes_flag=--generate-notes
first_release_tag=${release_tag%.*}.0  # What was the first release tag string for this release branch?
if [[ $release_tag != $first_release_tag ]]
then
	info "This appears to be a patch release $release_tag. Computing release notes starting from $first_release_tag"
	notes_flag="--notes-start-tag $first_release_tag"
fi
info "Opening the release creation page with many fields filled in."
info "Edit to taste and then click the 'Publish release' button to create it!"
echo
info "gh release create $release_tag --target $release_branch --verify-tag $notes_flag"
[[ -z $NOOP ]] && gh release create $release_tag --target $release_branch --verify-tag $notes_flag

echo
info "Done! Please review the release. Opening https://github.com/The-AI-Alliance/tapestry/releases/tag/$release_tag ..."
info "Hit ENTER to continue..."
read discard
$NOOP open https://github.com/The-AI-Alliance/tapestry/releases/tag/$release_tag
echo
info "Finished!"
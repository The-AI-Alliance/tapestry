#!/usr/bin/env zsh
#---------------------------------------------------------------------------
# Creates a new release in the GitHub repo.
#---------------------------------------------------------------------------

SCRIPT=$0
DIR=$(dirname $SCRIPT)
source $DIR/common.sh

help() {
	cat << EOF
Create a new release in the GitHub repo.

Usage: $SCRIPT [-h|--help] [-n|--noop] [-v|--verbose] milestone version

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
			NOOP=code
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
	show_help=--help
	$CHECK && show_help=
	error $show_help
elif $CHECK
then
	info "Milestone value ${CODE}$milestone${_END} and version value ${CODE}$version${_END} are valid." && exit 0
fi

release_branch="releases/$milestone"
release_tag="$milestone-$version"

info "Check if the release branch ${CODE}$release_branch${_END} already exists (e.g., we are patching a release...),"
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
	info "Release branch ${CODE}$release_branch${_END} needs to be created."
	info "First, we will make sure we are starting on the ${CODE}main${_END} branch."
	# If creating, we must start on main:
	main_branch=$(git rev-parse --abbrev-ref HEAD)
	if [[ $main_branch != main ]]
	then
		info "Switching to ${CODE}main${_END} ..."
		$NOOP git checkout main
		$NOOP git checkout -b $release_branch
	fi
else
	info "Release branch ${CODE}$release_branch${_END} already exists."
	$NOOP git checkout $release_branch
fi

# Are we now on the release branch (sanity check)?

if [[ -z $NOOP ]]  # This logic will fail here if we are in NOOP mode, so skip it.
then
	release_branch2=$(git rev-parse --abbrev-ref HEAD)
	[[ $release_branch2 != $release_branch ]] && error "BUG: We should be on the ${CODE}$release_branch${_END} branch, but we are on ${CODE}$release_branch2${_END} instead!!"
else
	info "Now working on the ${CODE}$release_branch${_END} branch."
fi

info "Tag the release branch. Use ${CODE}--force${_END} in case we tried once before, had to fix bugs,"
info "and are now trying again. (This is not ideal...)"

$NOOP git tag --force $release_tag

info "Push upstream, which may trigger workflows associated with releases."

$NOOP git push --set-upstream origin $release_branch
$NOOP git push --tags

info "Now opening the actions page. Please confirm that any actions invoked complete successfully."
tip  "If ${CODE}open https://github.com/The-AI-Alliance/tapestry/actions${_END} doesn't work on your system,"
tip  "try using ${CODE}⌘-click${_END} or ${CODE}^-click${_END} on the URL or copy and paste it into a browser window."
info -n "Hit ${BOLD}ENTER${_END_BOLD} to continue..."
read discard
info ""

$NOOP open https://github.com/The-AI-Alliance/tapestry/actions

info ""
info -n "Did ${BOLD}All${_END_BOLD} of the GitHub repo actions ${BOLD}SUCCEED${_END_BOLD}? [Y/n] "
read REPLY
case $REPLY in
	n*|N*)
		error "Look at the action details and fix any problems found, then run ${CODE}$SCRIPT${_END} again."
		;;
	*)
		;;
esac

info ""
info "Use the GitHub CLI tool ${CODE}gh${_END} to create a release."

command -v gh > /dev/null
if [[ $? -ne 0 ]]
then
	cat <<EOF | warning "The GitHub CLI tool ${CODE}gh${_END} was not found. Do this instead:" --
		1. Open ${CODE}https://github.com/The-AI-Alliance/tapestry/releases/new${_END}
		2. Use the ${CODE}Tag: Select tag${_END} menu to select ${CODE}$release_tag${_END}.
		3. Use the ${CODE}Target: ...${_END} menu to select ${CODE}$release_branch${_END}.
		4. Enter ${CODE}$release_tag${_END} for the title and any other wording you prefer.
		5. Click the ${CODE}Generate release notes${_END} button.
		6. Click the ${CODE}Publish release${_END} button.
EOF
	exit 0
fi

notes_flag=--generate-notes
first_release_tag=${release_tag%.*}.0  # What was the first release tag string for this release branch?
if [[ $release_tag != $first_release_tag ]]
then
	info "This appears to be a patch release ${CODE}$release_tag${_END}. Computing release notes starting from ${CODE}$first_release_tag${_END}"
	notes_flag="--notes-start-tag $first_release_tag"
fi
info ""
info "${CODE}gh release create $release_tag --target $release_branch --verify-tag $notes_flag${_END}"
[[ -z $NOOP ]] && gh release create $release_tag --target $release_branch --verify-tag $notes_flag

info ""
info "Done! Please review the release. Opening ${CODE}https://github.com/The-AI-Alliance/tapestry/releases/tag/$release_tag${_END}"
info -n "Hit ${BOLD}ENTER${_END_BOLD} to continue..."
read discard
info ""
$NOOP open https://github.com/The-AI-Alliance/tapestry/releases/tag/$release_tag
info ""
info "Finished!"
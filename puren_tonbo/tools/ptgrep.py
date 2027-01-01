#!/usr/bin/env python
# -*- coding: us-ascii -*-
# vim:ts=4:sw=4:softtabstop=4:smarttab:expandtab
r"""Command line tool to recursively Search Puren Tonbo files (plain text and encrypted notes).
Example encryption file formats; Tombo CHI Blowfish files, VimCrypt, AES-256.zip, etc.
Essentially; ack, ripgrep, pss, ag/The Silver Searcher for plain text and encrypted files.

    python -m puren_tonbo.tools.ptgrep -h
    python -m puren_tonbo.tools.ptgrep better puren_tonbo\tests\data
    python -m puren_tonbo.tools.ptgrep better puren_tonbo/tests/data
    python -m puren_tonbo.tools.ptgrep Better puren_tonbo/tests/data
    python -m puren_tonbo.tools.ptgrep -i better puren_tonbo/tests/data
    python -m puren_tonbo.tools.ptgrep -r th.n puren_tonbo/tests/data
    python -m puren_tonbo.tools.ptgrep --note-root=puren_tonbo/tests/data/ cruel
    python -m puren_tonbo.tools.ptgrep --note-root puren_tonbo/tests/data/ cruel
    python -m puren_tonbo.tools.ptgrep --note-root puren_tonbo/tests/data/aesop.txt cruel  # FIXME fails TODO test suite
    python -m puren_tonbo.tools.ptgrep cruel puren_tonbo/tests/data/
    python -m puren_tonbo.tools.ptgrep cruel puren_tonbo/tests/data/aesop.txt  # FIXME fails
    python -m puren_tonbo.tools.ptgrep -r the. puren_tonbo/tests/data/

    ptgrep King
    ptgrep -i King
    ptgrep --regex_search  K.ng
    ptgrep   K.ng
    ptgrep --search_encrypted --password=password King

"""

import codecs
import os
import optparse
#from optparse import OptionParser
import re
import sys
import time

try:
    import colorama
except ImportError:
    colorama = None

import puren_tonbo
from puren_tonbo import SearchCancelled


is_py3 = sys.version_info >= (3,)
is_win = sys.platform.startswith('win')

guess_color_available = colorama or (not is_win) or (is_win and ('TERM' in os.environ or 'TERM_PROGRAM' in os.environ))

# Default to no-color, external users then will always have a definition
color_error = ''
color_filename = ''
color_filename_zebra = ''
color_linenum = ''
color_searchhit = ''
color_reset = ''

# NOTE two branches, two different but equivalent sets of escape strings:
#   colorama installed -> values come from colorama constants
#       (e.g. color_reset == '\x1b[0m', color_filename == '\x1b[34m\x1b[40m')
#   no colorama        -> hand-written raw ANSI escapes below
#       (e.g. color_reset == '\x1b[00m', color_filename == '\x1b[01;34m')
# Both render the same on a terminal, but the literal strings differ, so
# never compare against or hardcode a literal - always use color_reset /
# color_filename / color_searchhit / etc. (see also the '\x1b[00m' note below).
if colorama:
    # TODO options for these? These are close facimiles to ripgrep default
    color_error = colorama.Fore.RED  # Background instead?
    color_filename = colorama.Fore.BLUE
    color_filename = colorama.Fore.BLUE + colorama.Back.BLACK
    #color_filename = colorama.Fore.YELLOW + colorama.Back.BLACK  # Windows (campbell) default Blue is hard to read with Windows 11 on Black, also see color_filename_zebra - https://github.com/clach04/puren_tonbo/issues/177
    #color_filename_zebra = color_filename + colorama.Back.WHITE  # TODO allow control and override of this
    color_filename_zebra = colorama.Back.BLUE  # TODO specify fg - TODO allow control and override of this
    color_filename_zebra = colorama.Fore.BLACK + colorama.Back.BLUE  # TODO specify fg - TODO allow control and override of this
    #color_filename_zebra = colorama.Fore.BLACK + colorama.Back.YELLOW  # TODO specify fg - TODO allow control and override of this - https://github.com/clach04/puren_tonbo/issues/177
    color_linenum = colorama.Fore.GREEN
    color_searchhit = colorama.Fore.RED
    color_reset = colorama.Style.RESET_ALL
else:
    if guess_color_available:
        # ansi color escape sequences
        color_error = '\x1b[31m'  # Fore.RED
        color_filename = '\x1b[01;34m'  # Fore.BLUE
        #color_filename_zebra = color_filename + '\x1b[47m'  # TODO allow control and override of this
        color_filename_zebra = '\x1b[44m'  # TODO specify fg - # TODO allow control and override of this
        color_linenum = '\x1b[01;32m'  # Fore.GREEN
        #color_searchhit = '\x1b[01;05;37;41m'  # Background Red, foreground flasshing white
        color_searchhit = '\x1b[31m'  # Fore.RED
        # NOTE '\x1b[00m' (2-digit padded, aligned with 01/04 above) is
        # functionally identical to '\x1b[0m' and '\x1b[m': SGR params are
        # parsed as decimal integers, leading zeros ignored, and 0 is the
        # default parameter for 'm'. Two-digit padding is a legacy shell /
        # LS_COLORS / /etc/DIR_COLORS alignment convention; colorama's
        # Style.RESET_ALL above emits '\x1b[0m', so code and tests must
        # never hardcode one form - compare against color_reset instead.
        # https://en.wikipedia.org/wiki/ANSI_escape_code
        # https://www.isthe.com/chongo/tech/comp/ansi_escapes.html
        color_reset = '\x1b[00m'

# TODO
"""
if not (os.environ.get('PYTHONIOENCODING') and py2 and win:
    warn
    'recommend PYTHONIOENCODING=ascii:backslashreplace  so as to avoid loss of characters'
    if sys.__stdout__.isatty() or sys.__stderr__.isatty():
        sleep / pause

"""

USAGE = "usage: %prog [options] [search_term] [dir_name_or_filename1] [dir_name_or_filename2...]"

PTGREP_STDOUT_MODE = os.environ.get('PTGREP_STDOUT_MODE', '')
if not PTGREP_STDOUT_MODE and is_win and not is_py3 and (not os.environ.get('PYTHONIOENCODING') or not os.environ.get('PYTHONUTF8')):
    # for python2 under Windows force hack, so that do not get UnicodeEncodeError: errors, set to 'disabled' to keep default behavior
    PTGREP_STDOUT_MODE = 'ascii:backslashreplace'  # FIXME review for Windows with Terminal rather than CMD.exe / Command Window
print(PTGREP_STDOUT_MODE)

sys_stdout = sys.stdout

def stdout_hack_required():
    if not PTGREP_STDOUT_MODE:
        return False
    if PTGREP_STDOUT_MODE:
        if PTGREP_STDOUT_MODE == 'disabled':
            return False
    return True

def stdout_hack():
    if not stdout_hack_required():
        return

    # NOTE1 py3 has reconfigure for stdout, py2 does NOT.
    # NOTE2 py3 also has detach() for stdout, py2 does NOT.
    if PTGREP_STDOUT_MODE == 'utf8':
        sys.stdout = codecs.getwriter("utf-8")(sys.stdout)
    else:
        sys.stdout = codecs.getwriter('ascii')(sys.stdout, errors='backslashreplace')  # don't loose detail
        #sys.stdout = codecs.getwriter('ascii')(sys.stdout, errors='xmlcharrefreplace')

def stdout_restore():
    if not stdout_hack_required():
        return
    sys.stdout = sys_stdout

def search_scope_label(search_encrypted, find_only_filename=False):
    """Human readable label for which notes a search covered.

    search_encrypted is tri-state: False (plain text only), True (plain and
    encrypted), 'only' (encrypted only). find_only_filename means file
    contents were never read, reported as a second parenthesised group.
    """
    if search_encrypted == 'only':
        scope = 'encrypted only'
    elif search_encrypted:
        scope = 'plain + encrypted'
    else:
        scope = 'plain text only; encrypted skipped'
    if find_only_filename:
        # second group, not nested parens
        return '%s [filenames only, contents not searched]' % scope
    return scope


def usage_error(message):
    """Print message plus usage, then exit non-zero.

    Was called but never defined, so the missing search term/path paths
    raised NameError instead of printing a usage message.
    """
    print(message)
    print(USAGE)
    sys.exit(2)


# TODO remove/replace args and consolidate into options
def highlight_filename(
    filename,
    regex_object,
    highlight_text_start,
    highlight_text_stop,
):
    """Wrap every regex match in a filename with highlight markers.

    Used for filename search results (--find_only_filename, fd) so matched
    text inside the name is visually highlighted, same as line matches
    (grep_string() does the equivalent for file content).

    Does nothing when highlight markers are None (e.g. use_color disabled,
    NO_COLOR, output not a TTY) or when the regex does not match.

    Whole relative path is processed, so matches in directory name parts
    are highlighted too - same semantics as the filename filter itself.

    NOTE the markers end with a full color_reset, which wipes whatever
    color surrounded the match (filename blue / zebra stripe background)
    for the rest of the line. Display code must re-apply the surrounding
    color after each embedded reset, see restore_line_color(). Revisit
    reverse-video/dedicated color pair alternative, see
    https://github.com/clach04/puren_tonbo/issues/177
    """
    if not highlight_text_start or not regex_object:
        return filename
    return regex_object.sub(
        lambda m: highlight_text_start + m.group(0) + highlight_text_stop,
        filename,
    )


def restore_line_color(line, color_prefix, color_reset):
    """Re-apply color_prefix after every full color_reset embedded in line.

    Search-hit highlights (color_searchhit ... color_reset) inside an
    already-colored line wipe the line's own color for all text after the
    match (e.g. 'BLUE red-match WHITE' instead of 'BLUE red-match BLUE').
    Re-applying the prefix after each reset keeps the filename color /
    zebra stripe running to the end of the line. No-op when no resets
    present (plain text, or custom non-escape highlight markers).
    """
    return str(line).replace(color_reset, color_reset + color_prefix)


def grep(search_term, paths_to_search, options, use_color, password_func, note_encoding):
    zebra_color_filenames = getattr(options, 'zebra_color_filenames', False)
    count_files_matched = getattr(options, 'count_files_matched', False)  # if true, count result filenames (starting at 1). Prefix filenames with a number
    ignore_case = options.ignore_case
    line_numbers = options.line_numbers == True  # include line numbers of match in file
    ripgrep = not options.grep
    search_encrypted = options.search_encrypted
    search_is_regex = options.regex_search == True  # TODO consider renaming to match option name
    only_filename_results = options.find_only_filename or options.files_with_matches  # do not include file content matches, just filenames in results
    find_only_filename = options.find_only_filename  # do NOT search file content, only search for filenames
    # Filename searches include both kinds of notes unless restricted by -k.
    if find_only_filename and search_encrypted != 'only':
        search_encrypted = True
    if zebra_color_filenames:
        count_files_matched = True
    fuzzy = options.fuzzy  # fuzzy filename match has no match positions, highlighting skipped
    filename_regex_object = None
    if (find_only_filename or only_filename_results) and not fuzzy:
        if not search_is_regex:
            regex_str = re.escape(search_term)
        else:
            regex_str = search_term
        if ignore_case:
            filename_regex_object = re.compile(regex_str, re.IGNORECASE)
        else:
            filename_regex_object = re.compile(regex_str)

    if options.time:
        start_time = time.time()
    try:
        stdout_hack()
        if options.highlight_text_start:
            # for now, just use as-is, don't mess with color
            highlight_text_start = options.highlight_text_start
            highlight_text_stop = options.highlight_text_stop or ''
        else:
            # Guess
            if use_color:
                highlight_text_start, highlight_text_stop = color_searchhit, color_reset
            else:
                highlight_text_start, highlight_text_stop = None, None

        if count_files_matched:
            result = []
            counter = 1  # manually count, rather than use enumerate()
        for path_to_search in paths_to_search:
            #print('%r' % ((search_term, path_to_search, search_is_regex, ignore_case, search_encrypted, password_func),))  # TODO make pretty and/or log instead
            notes = puren_tonbo.FileSystemNotes(path_to_search, note_encoding)

            for hit in notes.search(search_term, search_term_is_a_regex=search_is_regex, ignore_case=ignore_case, search_encrypted=search_encrypted, find_only_filename=find_only_filename, files_with_matches=options.files_with_matches, get_password_callback=password_func, highlight_text_start=highlight_text_start, highlight_text_stop=highlight_text_stop, fuzzy=options.fuzzy):
                filename, hit_detail = hit
                #filename = remove_leading_path(path_to_search, filename)  # abspath2relative()
                if filename:
                    if options.display_full_path:
                        filename = os.path.join(path_to_search, filename)
                    if count_files_matched:
                        # raw filename kept un-coloured - callers (e.g. ptig file_hits)
                        # use this list as real paths for cat/fzf/results
                        result.append(filename)
                    # highlighted copy for display only, raw filename stays
                    # un-coloured for the result list above
                    filename_h = highlight_filename(
                        filename,
                        filename_regex_object,
                        highlight_text_start,
                        highlight_text_stop,
                    )
                    if ripgrep or only_filename_results:
                        filename_h = '%s' % filename_h  # ripgrep/ack/ag uses filename only
                    else:
                        # grep - TODO should this be conditional on line numbers and/or wild card?
                        filename_h = '%s:' % filename_h
                    if count_files_matched:
                        filename_h = '[%d] %s' % (counter, filename_h)
                        counter += 1
                else:
                    # Single file grep, rather than recursive search
                    # do not want filename
                    filename_h = ''
                if use_color:
                    if not zebra_color_filenames:
                        color_prefix = color_filename
                    else:
                        # zebra_color_filenames  NOTE requires counter
                        if counter % 2:
                            color_prefix = color_filename_zebra
                        else:
                            color_prefix = color_filename
                    # embedded search-hit highlights end with a full
                    # color_reset which would wipe the filename/stripe color
                    # for the rest of the line (BLUE red-match WHITE);
                    # re-apply the line color after each embedded reset
                    filename_h = restore_line_color(filename_h, color_prefix, color_reset)
                    filename_h = color_prefix + filename_h + color_reset
                if only_filename_results:
                    print('%s' % (filename_h, ))
                    continue
                if ripgrep:
                    print('%s' % (filename_h, ))
                for result_hit_line, result_hit_text in hit_detail:
                    if use_color:
                        """
                        if not search_is_regex:
                            result_hit_text = result_hit_text.replace(search_term, color_searchhit + search_term + color_reset)  # no longer needed search func does highlight
                        """
                        # else TODO regex ripgrep search color highlighting
                        result_hit_line = color_linenum + str(result_hit_line) + color_reset
                    else:
                        result_hit_line = str(result_hit_line)
                    if ripgrep:
                        # ripgrep like - automatically includes numbers
                        print('%s:%s' % (result_hit_line, result_hit_text))
                    elif line_numbers:
                        # grep-like with numbers
                        print('%s%s:%s' % (filename_h, result_hit_line, result_hit_text))
                    else:
                        # grep-like without numbers
                        print('%s%s' % (filename_h, result_hit_text))
    except (SearchCancelled, KeyboardInterrupt) as info:
        print('search cancelled', info)
    finally:
        stdout_restore()
    if options.time:
        end_time = time.time()
        search_time = end_time - start_time
        print(
            'Query time: %.2f seconds (%s)'
            % (search_time, search_scope_label(search_encrypted, find_only_filename))
        )
    if count_files_matched:
        return result


class MyParser(optparse.OptionParser):
    def format_epilog(self, formatter):
        """Preserve newlines present in epilog parameter to OptionParser"""
        return self.expand_prog_name(self.epilog or '')

ptgrep_description = 'A grep/ripprep like tool. Use "--" to specify search terms that start with a dash/hypen/minus "-"'
ptgrep_examples = '''
Examples:

Find all instances of "king", case-insensitive (note; matches `taking`):

    %prog -i king

Find all words "king", case-insensitive using a regex:

    %prog -i -r \bking\b

Find all instances of "king" but not "aking", "iking", or "lking", case-insensitive using a regex:

    %prog -i -r [^ail]king

find different words with regex

    %prog    -r "cruel|better"
    %prog -i -r "cruel|better"
    %prog    -r "cru.l|b.tter"

find "-feast" which looks like a command line argument:

    %prog -- -feast

find filenames with regex

    %prog -y -r ^aesop

find filenames that have an ISO date in either dirname or filename

    %prog -y -r "202[0-9]-[0-9][0-9]-[0-9][0-9]"

find filenames encrypted with regex

    %prog -y -e -r ^aesop

find filenames ONLY encrypted with regex

    %prog -y -k -r ^aesop

'''


def main(argv=None):
    if argv is None:
        argv = sys.argv

    if is_py3:
        stream_encoding = 'utf-8'  # FIXME hard coded

    # TODO mix of snake_case and hypen-case flags/options; list-formats/list_formats and note-root/note_root
    parser = MyParser(usage=USAGE, version="%%prog %s" % puren_tonbo.__version__,
                            description=ptgrep_description,
                            epilog=ptgrep_examples
    )
    parser.add_option("--list-formats", help="Which encryption/file formats are available", action="store_true")
    parser.add_option("--list-all-formats", help="List all (non-Raw) encryption/file formats are suportted (potentially not available", action="store_true")
    parser.add_option("--note-root", help="Directory of notes, or dir_name_or_filename1.... will pick up from config file and default to '.'")
    parser.add_option("--highlight-text-start", "--highlight_text_start", help="Prefix marker for hits")
    parser.add_option("--highlight-text-stop", "--highlight_text_stop", help="Postfix marker for hits")
    parser.add_option("-i", "--ignore_case", help="Case insensitive search", action="store_true")
    parser.add_option("-I", "--case_sensitive", "--case-sensitive", help="Case sensitive search (override insensitive flag)", action="store_true")
    parser.add_option("-y", "--find-only-filename", "--find_only_filename", help="Only search filenames, do not search file content", action="store_true")  # TODO see -g options for rg-like tools (note glob spec is different)
    parser.add_option("--fuzzy", help="Fuzzy match filenames", action="store_true")
    parser.add_option("-l", "--files-with-matches", "--files_with_matches", help="Only print filenames, do not display matches in file content", action="store_true")
    parser.add_option("-r", "--regex_search", help="Treat search term as a regex (default is to treat as literal word/phrase)", action="store_true")
    parser.add_option("-n", "--line_numbers", "--line-number", help="Print line number with output lines (grep format only)", action="store_true")
    parser.add_option("-s", "--search_term", help="Term to search for, if omitted, [search_term] is used instead")
    parser.add_option("-c", "--codec", help="Override config file encoding (can be a list TODO format comma?)")
    parser.add_option("-p", "--password", help="password, if omitted and OS env PT_PASSWORD is set use that, next checks keyring, if missing prompt")
    parser.add_option("-P", "--password_file", help="file name where password is to be read from, trailing blanks are ignored")
    parser.add_option("-t", "--time", action="store_true")
    parser.add_option("-e", "--search_encrypted", help='Search encrypted files (default false)', action="store_true")
    parser.add_option("-k", "--search_encrypted_only", help='Search encrypted files (default false)', action="store_const", const='only', dest='search_encrypted')
    parser.add_option("-v", "--verbose", help='Print query search time', action="store_true")
    parser.add_option("--config-file", "--config_file", help="Override config file")
    parser.add_option("--grep", "--no-heading", help='Use grep-like output format instead of ripgrep-like', action="store_true")
    parser.add_option("--display-full-path", "--display_full_path", help='Display full/absolute path/URI in results for note filename', action="store_true")
    parser.add_option("--zebra", "--zebra_color_filenames", "--zebra-color-filenames", help='Display alternate filenames with different (zebra) stripe color (note, counts filenames)', action="store_true", dest='zebra_color_filenames')
    """ TODO
    -p, --password=PASSWORD: Password to use for all encrypted notes (if omitted will be prompted for password,
        specifying password at command line can be a security risk as password _may_ be visible in process/task list and/or shell history)
    """
    # TODO add option to use search only encrypted files (i.g. ignore *.txt and *.md files)
    # TODO add option similar to grep -A/B/C for lines of context?

    (options, args) = parser.parse_args(argv[1:])
    #print('%r' % ((options, args),))  # DEBUG
    verbose = options.verbose
    if verbose:
        print('Python %s on %s' % (sys.version.replace('\n', ' - '), sys.platform))
    if options.list_formats or options.list_all_formats:
        puren_tonbo.print_version_info(list_all=options.list_all_formats)
        return 0

    if not args:
        parser.print_usage()
        return 1

    in_filename = args[0]

    if options.password_file:
        f = open(options.password_file, 'rb')
        password_file = f.read()
        f.close()
        password_file = password_file.strip()
    else:
        password_file = None

    password = options.password or password_file or os.environ.get('PT_PASSWORD') or puren_tonbo.keyring_get_password() or puren_tonbo.caching_console_password_prompt
    if password and not callable(password) and not isinstance(password, bytes):
        password = password.encode('us-ascii')


    ###################
    if options.search_term:
        search_term = options.search_term
    else:
        try:
            search_term = args.pop(0)
        except IndexError:
            ## missing search term
            #raise optionparse.Usage('missing search term')
            #optionparse.exit_exception() ##FIXME update exit_exception to append error text to end of usage instead-of "instead of" logic
            #optionparse.exit('missing search term') ##FIXME update exit_exception to append error text to end of usage instead-of "instead of" logic
            usage_error('ERROR: Missing search term')  # FIXME not implemented

    config = puren_tonbo.get_config(options.config_file)
    if options.note_root:
        paths_to_search = [options.note_root]
    else:
        paths_to_search = args or [config.get('note_root', '.')]
        if not paths_to_search:
            usage_error('ERROR: Missing search path/directory')  # should never happen now, here just-in-case

    if options.codec:
        note_encoding = options.codec
    else:
        note_encoding = config['codec']

    use_color = False
    if os.environ.get('NO_COLOR') or not sys.stdout.isatty():  # NO_COLOR https://no-color.org/
        # skips processing for doing highlighting
        use_color = False
    elif colorama:
        # TODO only do below for Windows? looks like it may be a NOOP so may not need a windows check
        try:
            colorama.just_fix_windows_console()
        except AttributeError:
            # older version, for example '0.4.4'
            colorama.init()
        use_color = True
    else:
        if guess_color_available:
            use_color = True


    """
    if options.password:
        password_func = gen_static_password(options.password).gen_func()
    else:
        path_to_search = paths_to_search[0]  # TODO cleanup
        caching_console_password_prompt = gen_caching_get_password(dirname=path_to_search).gen_func()
        password_func = caching_console_password_prompt
    """

    password_func = password
    if options.time and options.search_encrypted and callable(password_func):
        # Only pre-fetch when encrypted notes are actually in scope. The prompt
        # used to fire for every -t run, even plain-text-only searches.
        # When search_encrypted is False the walk only visits plaintext notes,
        # and note_contents_load_filename() only calls get_pass when
        # handler_class.needs_key - so no prompt can happen anyway.
        # Pre-fetching keeps user typing out of the timing for the encrypted
        # case, at the cost of prompting even if the tree has no encrypted notes.
        print('timing requested and encrypted search enabled, grabbing password now so as to not time user interactions (for single/same password scenerio)')
        # for_decrypt=True so the user is prompted once, not twice: the
        # two-prompt flow is the encrypt-time confirmation check, and this is a
        # search. The lazy path (note_contents_load_filename) already passes it.
        _ = password_func(for_decrypt=True)

    if options.case_sensitive:
        options.ignore_case = False  # doesn't matter what original ignore_case flag/setting was

    grep(search_term, paths_to_search, options, use_color, password_func, note_encoding)

    return 0


if __name__ == "__main__":
    sys.exit(main())

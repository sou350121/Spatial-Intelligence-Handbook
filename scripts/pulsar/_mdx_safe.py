"""Escape generated prose for MDX; preserve fenced and inline code verbatim."""
import re


def compatible_comments(text):
    """Hide standalone metadata in standard Markdown reference titles.

    Keep the original HTML markers inside the title so existing metadata readers
    and source-ID deduplication still see exactly the same payload.
    """
    result=[];plain=[];fence=None
    def flush():
        block=''.join(plain)
        def convert(match):
            indent,comment,tail=match.groups()
            quote='"' if '"' not in comment else "'" if "'" not in comment else None
            if quote is None or re.search(r'\n\s*\n',comment):
                return match.group(0)  # CI's real MDX compiler rejects unsupported output.
            return indent+'[//]: # '+quote+comment+quote+tail
        result.append(re.sub(r'^( {0,3})(<!--[\s\S]*?-->)([ \t]*)$',convert,block,flags=re.M));plain.clear()
    for line in text.splitlines(keepends=True):
        marker=re.match(r'^ {0,3}(`{3,}|~{3,})',line)
        if marker:
            flush();token=marker.group(1)
            if fence is None:fence=token
            elif token[0]==fence[0] and len(token)>=len(fence) and not line[marker.end():].strip():fence=None
            result.append(line)
        elif fence:result.append(line)
        else:plain.append(line)
    flush();return ''.join(result)


def _math_parts(line):
    """Only paired, unescaped dollar runs can enclose inline math."""
    tokens = re.finditer(r'<!--|-->|\x60+|\$+', line)
    previous = 0
    for m in tokens:
        token = m[0]
        if token.startswith('$'):
            start = m.start()
            while start and line[start-1] == '\\':
                start -= 1
            if (m.start() - start) % 2:
                continue
        yield line[previous:m.start()], None
        yield token, m.end()
        previous = m.end()
    yield line[previous:], None


def safe_markdown(text):
    output=[];fence=None;inline=None;comment=False;display=False
    lines=text.splitlines(keepends=True)
    for row,line in enumerate(lines):
        if display:
            end=re.fullmatch(r'([^$\n]+)\$\$[ \t]*(\n?)',line)
            if end and end[1].strip() and not end[1].endswith('\\'):
                output.append(end[1]+'\n$$'+end[2])
                display=False
                continue
            output.append(line)
            if line.strip()=='$$':display=False
            continue
        # Split an attached display delimiter only for a complete multi-line
        # formula. Never consume a paragraph, a second opener or a code fence.
        if not fence and not inline and not comment:
            start=re.fullmatch(r'( {0,3})\$\$([^$\n]+)\n',line)
            if start and start[2].strip():
                for j in range(row+1,min(len(lines),row+81)):
                    part=lines[j].strip()
                    if not part or part.startswith(('```','~~~','<!--','#','>','|')):break
                    if '$' not in part:continue
                    if re.fullmatch(r'[^$]*\$\$',part) and not part.endswith('\\$$'):
                        output.append(start[1]+'$$\n'+start[2]+'\n')
                        display=True
                    break
                if display:continue
        if not fence and not inline and not comment and line.strip()=='$$':
            display=True;output.append(line);continue
        if not line.strip() and not fence and not comment:
            inline=None
        marker=re.match(r'^ {0,3}(`{3,}|~{3,})',line)
        if marker and inline is None and not comment:
            token=marker.group(1)
            if fence is None:fence=token
            elif token[0]==fence[0] and len(token)>=len(fence) and not line[marker.end():].strip():fence=None
            output.append(line);continue
        if fence:
            output.append(line);continue
        math=None
        parts=list(_math_parts(line))
        last={t:i for i,(t,pos) in enumerate(parts) if pos is not None}
        for i,(part,end) in enumerate(parts):
            if comment:
                output.append(part)
                if part=='-->':comment=False
            elif part=='<!--' and inline is None:
                comment=True;output.append(part)
            elif end is not None and part in {'$','$$'} and inline is None:
                if math is None and last[part] > i:
                    math=part
                elif math==part:math=None
                output.append(part)
            elif math:output.append(part)
            elif part and set(part)=={'`'}:
                if inline is None:inline=part
                elif part==inline:inline=None
                output.append(part)
            elif inline:output.append(part)
            else:
                for piece in re.split(r'(<(?:br|hr)\s*/?>)',part,flags=re.I):
                    if re.fullmatch(r'<(?:br|hr)\s*/?>',piece,flags=re.I):
                        output.append(re.sub(r'\s*/?>$',' />',piece))
                    else:output.append(piece.replace('<','&lt;').replace('{','&#123;').replace('}','&#125;'))
    return compatible_comments(''.join(output))

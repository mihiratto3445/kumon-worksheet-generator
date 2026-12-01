"""
Worksheet Generator
Creates Kumon-style worksheets with proper formatting and layout matching actual Kumon worksheets
"""

from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, cm
from reportlab.platypus import Flowable, SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle, Image as RLImage, BaseDocTemplate, PageTemplate, Frame
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT
from reportlab.lib.colors import black, HexColor, white
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.pdfmetrics import stringWidth
import os
import re
import json
import random
from datetime import datetime
from xml.sax.saxutils import escape
import topic_problems

# Unicode font so √ ≤ ≥ ² ∫ → ● − etc. print correctly (Helvetica lacks them)
_FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'fonts')
try:
    pdfmetrics.registerFont(TTFont('DejaVuSans', os.path.join(_FONT_DIR, 'DejaVuSans.ttf')))
    pdfmetrics.registerFont(TTFont('DejaVuSans-Bold', os.path.join(_FONT_DIR, 'DejaVuSans-Bold.ttf')))
    pdfmetrics.registerFontFamily('DejaVuSans', normal='DejaVuSans', bold='DejaVuSans-Bold',
                                  italic='DejaVuSans', boldItalic='DejaVuSans-Bold')
    MATH_FONT, MATH_FONT_BOLD = 'DejaVuSans', 'DejaVuSans-Bold'
except Exception:
    MATH_FONT, MATH_FONT_BOLD = 'Helvetica', 'Helvetica-Bold'

# Plain whole-number +, -, × problems, e.g. "47 + 38 =", "52 - 19", "12 + 5 + 8 =", "6 × 9 ="
_OP_CHARS = r'+\-−–×xX*'
_ARITH_RE = re.compile(r'^\s*(\d+)((?:\s*[' + _OP_CHARS + r']\s*\d+)+)\s*=?\s*(?:_+|\?)?\s*$')
_TERM_RE = re.compile(r'([' + _OP_CHARS + r'])\s*(\d+)')
_OP_NORMAL = {'+': '+', '-': '−', '−': '−', '–': '−', '×': '×', 'x': '×', 'X': '×', '*': '×'}

# Short purely numeric problems (e.g. "56 ÷ 7 =") that fit in a grid cell
_SHORT_NUMERIC_RE = re.compile(r'^[\d\s+\-−–×*÷/=().?_]+$')
SHORT_PROBLEM_MAX_CHARS = 20

# Share of +/−/× problems drawn in vertical (column) format (1.0 = all of them)
VERTICAL_RATIO = 1.0
VERTICAL_FONT = MATH_FONT
VERTICAL_FONT_SIZE = 16


def parse_vertical_arithmetic(problem_text):
    """
    Return (operator, [operands]) if the problem is simple addition, subtraction
    or multiplication that can be written vertically, otherwise None.
    Addition may have up to 4 numbers; subtraction and multiplication exactly 2.
    Multiplication puts the number with more digits on top, as written by hand.
    """
    match = _ARITH_RE.match(problem_text)
    if not match:
        return None
    terms = _TERM_RE.findall(match.group(2))
    ops = {_OP_NORMAL[op] for op, _ in terms}
    if len(ops) != 1:
        return None
    op = ops.pop()
    operands = [match.group(1)] + [num for _, num in terms]
    if op in ('−', '×') and len(operands) != 2:
        return None
    if op == '+' and len(operands) > 4:
        return None
    if op == '×' and len(operands[1]) > len(operands[0]):
        operands.reverse()
    return op, operands


_EXPONENT_RE = re.compile(r'\^\s*(\([^()]*\)|[-−]?[\w.]+)')


def math_markup(text):
    """Problem text -> ReportLab paragraph markup: escape <, >, & and draw ^ exponents as superscripts"""
    text = escape(text.strip())
    def to_super(m):
        exp = m.group(1)
        if exp.startswith('(') and exp.endswith(')'):
            exp = exp[1:-1]
        return f'<super>{exp}</super>'
    text = _EXPONENT_RE.sub(to_super, text)
    text = re.sub(r'_{3,}', '_' * 6, text)                                # roomier answer blanks
    return re.sub(r' {2,}', lambda m: '&nbsp;' * (len(m.group()) + 1), text)  # keep deliberate gaps


# A fraction: numerator / denominator, each a (bracketed group) or a single token, e.g.
# "3/4", "dy/dx", "(x² − 9) / (x + 3)", "3/(x − 2)".  Mixed numbers ("2 1/3") come out naturally.
_FRAC_TOKEN = r'(?:\([^()]*\)|[\w.²³⁴ⁿ]+(?:\^\S+)?)'
_FRAC_RE = re.compile(r'(' + _FRAC_TOKEN + r')\s*/\s*(' + _FRAC_TOKEN + r')')
_LONG_DIV_RE = re.compile(r'^\s*(\d+)\s*÷\s*(\d+)\s*=?\s*$')


def has_fraction(problem_text):
    return bool(_FRAC_RE.search(problem_text))


def parse_long_division(problem_text):
    """(dividend, divisor) for whole-number division written with the long-division bracket:
    dividends of 3+ digits (Level D style). Short facts like "56 ÷ 7" stay horizontal."""
    m = _LONG_DIV_RE.match(problem_text)
    if m and len(m.group(1)) >= 3:
        return m.group(1), m.group(2)
    return None


def _strip_brackets(t):
    t = t.strip()
    return t[1:-1].strip() if t.startswith('(') and t.endswith(')') else t


def _text_runs(text):
    """Split text into (string, is_superscript) runs for ^ exponents"""
    runs, pos = [], 0
    for m in _EXPONENT_RE.finditer(text):
        runs.append((text[pos:m.start()], False))
        runs.append((_strip_brackets(m.group(1)), True))
        pos = m.end()
    runs.append((text[pos:], False))
    return [r for r in runs if r[0]]


class MathLine(Flowable):
    """One line of math with fractions drawn stacked (numerator over a bar over denominator)"""

    def __init__(self, text, font_size=16, label=None, label_width=None, label_size=11):
        super().__init__()
        self.label, self.label_size = label, label_size
        self.label_width = label_width
        self.base_size = font_size
        self.parts = []  # ('text', s) or ('frac', num, den)
        text = re.sub(r'_{3,}', '_' * 6, text.strip())
        pos = 0
        for m in _FRAC_RE.finditer(text):
            before = text[pos:m.start()]
            # A mixed number's whole part sits right against its fraction
            if re.search(r'\d $', before) and re.match(r'\d', m.group(1)):
                before = before[:-1]
            self.parts.append(('text', before))
            self.parts.append(('frac', _strip_brackets(m.group(1)), _strip_brackets(m.group(2))))
            pos = m.end()
        self.parts.append(('text', text[pos:]))
        self.size = font_size

    def _run_width(self, text, size):
        return sum(stringWidth(t, MATH_FONT, size * (0.65 if sup else 1)) for t, sup in _text_runs(text))

    def _draw_run(self, c, x, y, text, size):
        for t, sup in _text_runs(text):
            fs = size * (0.65 if sup else 1)
            c.setFont(MATH_FONT, fs)
            c.drawString(x, y + (size * 0.4 if sup else 0), t)
            x += stringWidth(t, MATH_FONT, fs)
        return x

    def _label_w(self):
        if not self.label:
            return 0
        natural = stringWidth(f"({self.label}) ", MATH_FONT_BOLD, self.label_size)
        return max(self.label_width or 0, natural)

    def _content_width(self, size):
        w = 0
        for part in self.parts:
            if part[0] == 'text':
                w += self._run_width(part[1], size)
            else:
                fs = size * 0.9
                w += max(self._run_width(part[1], fs), self._run_width(part[2], fs)) + 6
        return w

    def wrap(self, avail_width, avail_height):
        self.size = self.base_size
        # shrink rather than overflow a narrow cell
        while self.size > 8 and self._label_w() + self._content_width(self.size) > avail_width:
            self.size -= 0.5
        self.width = self._label_w() + self._content_width(self.size)
        self.height = self.size * 2.5
        return self.width, self.height

    def draw(self):
        c, size = self.canv, self.size
        baseline = size * 1.0
        axis = baseline + size * 0.3        # fraction bar height
        if self.label:
            c.setFont(MATH_FONT_BOLD, self.label_size)
            c.drawString(0, baseline, f"({self.label})")
        x = self._label_w()
        for part in self.parts:
            if part[0] == 'text':
                x = self._draw_run(c, x, baseline, part[1], size)
                continue
            fs = size * 0.9
            num_w, den_w = self._run_width(part[1], fs), self._run_width(part[2], fs)
            bar_w = max(num_w, den_w) + 4
            self._draw_run(c, x + 1 + (bar_w - num_w) / 2, axis + size * 0.22, part[1], fs)
            self._draw_run(c, x + 1 + (bar_w - den_w) / 2, axis - size * 0.95, part[2], fs)
            c.setLineWidth(0.9)
            c.line(x + 1, axis, x + 1 + bar_w, axis)
            x += bar_w + 6


class LongDivision(Flowable):
    """Long division in bracket form: divisor ) dividend, with room for the quotient and working"""

    def __init__(self, dividend, divisor, label, font_size=16):
        super().__init__()
        self.dividend, self.divisor, self.label, self.size = dividend, divisor, label, font_size
        dw = stringWidth('0', MATH_FONT, font_size)
        self.label_w = 0.4 * inch
        self.divisor_w = len(divisor) * dw + 4
        self.dividend_w = len(dividend) * dw + 8
        self.row = font_size + 6
        work_rows = 2 * max(1, len(dividend) - len(divisor) + 1)
        self.width = self.label_w + self.divisor_w + 8 + self.dividend_w
        self.height = self.row * (2 + work_rows)

    def wrap(self, avail_width, avail_height):
        return self.width, self.height

    def draw(self):
        c, size = self.canv, self.size
        top = self.height
        dividend_y = top - 2 * self.row + 4          # quotient row above, then dividend
        bar_y = dividend_y + size + 2
        c.setFont(MATH_FONT_BOLD, 11)
        c.drawString(0, dividend_y, f"({self.label})")
        c.setFont(MATH_FONT, size)
        x = self.label_w
        c.drawRightString(x + self.divisor_w, dividend_y, self.divisor)
        bx = x + self.divisor_w + 4
        c.setLineWidth(1.3)
        # the curved bracket, then the bar over the dividend
        c.bezier(bx, bar_y, bx + 6, bar_y - 6, bx + 6, dividend_y - 2, bx, dividend_y - 6)
        c.line(bx, bar_y, bx + 4 + self.dividend_w, bar_y)
        c.drawString(bx + 8, dividend_y, self.dividend)


def is_short_numeric(problem_text):
    """True for short number-only problems that read well in the compact grid"""
    return (len(problem_text) <= SHORT_PROBLEM_MAX_CHARS
            and bool(_SHORT_NUMERIC_RE.match(problem_text)))

class WorksheetGenerator:
    def __init__(self):
        self.page_width, self.page_height = letter
        self.load_design_spec()
        self.setup_styles()
    
    def load_design_spec(self):
        """Load design specifications from JSON file"""
        try:
            with open('design_spec.json', 'r') as f:
                self.design = json.load(f)
        except:
            # Default design specs
            self.design = {
                "colors": {
                    "primary": "#000000",
                    "secondary": "#4B2E83",
                    "background": "#FFFFFF",
                    "table_bg": "#E0E0E0",
                    "footer_text": "#808080"
                }
            }
    
    def setup_styles(self):
        """Setup text styles based on Kumon worksheet design"""
        self.styles = getSampleStyleSheet()
        
        # Header styles
        self.styles.add(ParagraphStyle(
            name='KumonLogo',
            parent=self.styles['Normal'],
            fontSize=18,
            fontName='Helvetica-Bold',
            textColor=HexColor(self.design.get('colors', {}).get('secondary', '#4B2E83')),
            leading=22
        ))
        
        self.styles.add(ParagraphStyle(
            name='LevelIdentifier',
            parent=self.styles['Normal'],
            fontSize=14,
            fontName='Helvetica-Bold',
            textColor=HexColor(self.design.get('colors', {}).get('secondary', '#4B2E83')),
            leading=18
        ))
        
        self.styles.add(ParagraphStyle(
            name='WorksheetTitle',
            parent=self.styles['Normal'],
            fontSize=16,
            fontName='Helvetica-Bold',
            textColor=HexColor(self.design.get('colors', {}).get('secondary', '#4B2E83')),
            alignment=TA_CENTER,
            leading=20,
            spaceAfter=12
        ))
        
        self.styles.add(ParagraphStyle(
            name='StudentField',
            parent=self.styles['Normal'],
            fontSize=11,
            fontName='Helvetica',
            leading=14
        ))
        
        # Problem styles
        self.styles.add(ParagraphStyle(
            name='Problem',
            parent=self.styles['Normal'],
            fontSize=12,
            fontName=MATH_FONT,
            alignment=TA_LEFT,
            leading=17
        ))
        
        # Bigger print for the preschool levels
        self.styles.add(ParagraphStyle(
            name='ProblemLarge',
            parent=self.styles['Problem'],
            fontSize=18,
            leading=26
        ))

        self.styles.add(ParagraphStyle(
            name='ArithmeticHorizontal',
            parent=self.styles['Normal'],
            fontSize=VERTICAL_FONT_SIZE,
            fontName=VERTICAL_FONT,
            alignment=TA_LEFT,
            leading=VERTICAL_FONT_SIZE + 4
        ))
        
        self.styles.add(ParagraphStyle(
            name='ProblemNumber',
            parent=self.styles['Normal'],
            fontSize=11,
            fontName='Helvetica-Bold',
            alignment=TA_LEFT,
            leading=14
        ))
        
        self.styles.add(ParagraphStyle(
            name='Instruction',
            parent=self.styles['Normal'],
            fontSize=12,
            fontName='Helvetica-Bold',
            alignment=TA_LEFT,
            leading=16
        ))
    
    def generate_pdf(self, problems, level, topic, layout_style='medium_spaced', output_dir='output',
                     instruction=None):
        """
        Generate a PDF worksheet with front and back pages matching Kumon style
        
        Args:
            problems: List of problem strings
            level: Kumon level (e.g., 'B', 'H', 'K')
            topic: Topic name
            layout_style: Layout style from kumon_levels.json
            output_dir: Directory to save PDF
            instruction: What the student should do; defaults to the topic's instruction
            
        Returns:
            Path to generated PDF file
        """
        os.makedirs(output_dir, exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"worksheet_level_{level}_{timestamp}.pdf"
        filepath = os.path.join(output_dir, filename)
        
        # Determine layout type based on level
        is_advanced_level = level in ['G', 'H', 'I', 'J', 'K', 'L', 'M', 'N', 'O']
        use_two_columns = is_advanced_level
        
        doc = SimpleDocTemplate(
            filepath,
            pagesize=letter,
            rightMargin=0.75*inch,
            leftMargin=0.75*inch,
            topMargin=0.75*inch,
            bottomMargin=0.75*inch,
            title=f"Math Practice Level {level} - {topic}"
        )
        
        story = []
        self._problem_style = 'ProblemLarge' if layout_style == 'large_spaced' else 'Problem'
        if instruction is None:
            instruction = topic_problems.instruction_for(level, topic)

        vertical_flags = self._choose_vertical(problems)

        # Split problems for front and back
        mid_point = len(problems) // 2
        front_problems = problems[:mid_point]
        back_problems = problems[mid_point:]

        # Front page
        story.extend(self._create_header(level, topic, page_num=1))
        story.extend(self._create_instruction(instruction))
        story.extend(self._create_problems_section(
            front_problems,
            use_two_columns=use_two_columns,
            level=level,
            vertical_flags=vertical_flags[:mid_point]
        ))

        story.append(PageBreak())

        # Back page (simpler, no full header)
        story.extend(self._create_back_page_header(level))
        story.extend(self._create_instruction(instruction))
        story.extend(self._create_problems_section(
            back_problems,
            use_two_columns=use_two_columns,
            level=level,
            start_number=len(front_problems) + 1,
            vertical_flags=vertical_flags[mid_point:]
        ))
        
        # Build PDF with custom footer
        doc.build(story, onFirstPage=self._add_footer, onLaterPages=self._add_footer)
        return filepath
    
    def _add_footer(self, canvas, doc):
        """Small page footer: level/page reference only"""
        canvas.saveState()
        canvas.setFont('Helvetica', 7)
        canvas.setFillColor(HexColor(self.design.get('colors', {}).get('footer_text', '#808080')))
        canvas.drawRightString(self.page_width - 0.75*inch, 0.45*inch, f"Page {doc.page}")
        canvas.restoreState()

    def _create_header(self, level, topic, page_num=1):
        """Create the header section matching Kumon style"""
        content = []
        
        # Neutral heading and level identifier (top left); no third-party trademarks
        logo_text = "<b>MATH PRACTICE</b>"
        content.append(Paragraph(logo_text, self.styles['KumonLogo']))
        content.append(Spacer(1, 0.1*inch))
        
        # Level identifier (e.g., "K 91 a")
        level_id = f"<b>{level} {page_num} a</b>" if page_num > 0 else f"<b>{level}</b>"
        content.append(Paragraph(level_id, self.styles['LevelIdentifier']))
        content.append(Spacer(1, 0.15*inch))
        
        # Title (centered)
        title_text = f"<b>{topic}</b>"
        content.append(Paragraph(title_text, self.styles['WorksheetTitle']))
        content.append(Spacer(1, 0.1*inch))
        
        # Student information fields
        student_table_data = [
            ['Time : to :', 'Date', 'Name']
        ]
        student_table = Table(student_table_data, colWidths=[2*inch, 1.5*inch, 2*inch])
        student_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 11),
            ('LINEBELOW', (0, 0), (-1, -1), 0.5, black),
            ('VALIGN', (0, 0), (-1, -1), 'BOTTOM'),
            ('LEFTPADDING', (0, 0), (-1, -1), 0),
            ('RIGHTPADDING', (0, 0), (-1, -1), 0),
        ]))
        content.append(student_table)
        content.append(Spacer(1, 0.15*inch))
        
        # Performance tracking table
        perf_table_data = [
            ['100%', '90%', '80%', '70%', '69%~'],
            ['(mistakes) 0', '—', '1', '—', '2~']
        ]
        perf_table = Table(perf_table_data, colWidths=[1.5*inch]*5)
        perf_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), HexColor(self.design.get('colors', {}).get('table_bg', '#E0E0E0'))),
            ('TEXTCOLOR', (0, 0), (-1, -1), black),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('FONTNAME', (0, 1), (-1, 1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, 1), 10),
            ('GRID', (0, 0), (-1, -1), 1, black),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('ROWBACKGROUNDS', (0, 0), (-1, -1), [HexColor('#F5F5F5'), white]),
        ]))
        content.append(perf_table)
        content.append(Spacer(1, 0.3*inch))
        
        return content
    
    def _create_instruction(self, instruction):
        if not instruction:
            return []
        return [Paragraph(escape(instruction), self.styles['Instruction']), Spacer(1, 0.1*inch)]

    def _create_back_page_header(self, level):
        """Create simplified header for back page"""
        content = []
        level_id = f"<b>{level}</b>"
        content.append(Paragraph(level_id, self.styles['LevelIdentifier']))
        content.append(Spacer(1, 0.2*inch))
        return content
    
    def _choose_vertical(self, problems):
        """
        Decide which problems are drawn vertically: about VERTICAL_RATIO of the
        +/- problems, with the horizontal ones scattered at random.
        Returns a list of booleans aligned with `problems`.
        """
        eligible = [i for i, p in enumerate(problems) if parse_vertical_arithmetic(p)]
        num_horizontal = round(len(eligible) * (1 - VERTICAL_RATIO))
        horizontal = set(random.sample(eligible, num_horizontal))
        return [i in eligible and i not in horizontal for i in range(len(problems))]

    def _vertical_problem(self, problem_text, problem_number):
        """Build a flowable showing a +/−/× problem stacked in columns with an answer line"""
        op, operands = parse_vertical_arithmetic(problem_text)

        digit_width = stringWidth('0', VERTICAL_FONT, VERTICAL_FONT_SIZE)
        longest = max(len(n) for n in operands)
        if op == '×':
            # A product can have as many digits as both factors together
            answer_digits = len(operands[0]) + len(operands[1])
        else:
            # Leave room for one extra digit in the answer (carrying)
            answer_digits = longest + 1
        num_col_width = max(longest, answer_digits) * digit_width + 4
        op_col_width = max(stringWidth(c, VERTICAL_FONT, VERTICAL_FONT_SIZE) for c in '+−×') + 6

        # Blank space under the line for the answer; multi-digit multiplication
        # also needs a row per partial product plus the final sum
        answer_rows = len(operands[1]) + 1 if op == '×' and len(operands[1]) > 1 else 1
        answer_space = answer_rows * (VERTICAL_FONT_SIZE + 6) + 4

        rows = [['', operands[0]]] + [[op, n] for n in operands[1:]]

        stack = Table(rows, colWidths=[op_col_width, num_col_width])
        stack.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), VERTICAL_FONT),
            ('FONTSIZE', (0, 0), (-1, -1), VERTICAL_FONT_SIZE),
            ('LEADING', (0, 0), (-1, -1), VERTICAL_FONT_SIZE + 4),
            ('ALIGN', (0, 0), (0, -1), 'LEFT'),
            ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
            ('LEFTPADDING', (0, 0), (-1, -1), 0),
            ('RIGHTPADDING', (0, 0), (-1, -1), 2),
            ('TOPPADDING', (0, 0), (-1, -1), 1),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 1),
            # Answer line under the last number, spanning operator and digits
            ('LINEBELOW', (0, -1), (-1, -1), 1.5, black),
        ]))

        number = Paragraph(f"<b>({problem_number})</b>", self.styles['ProblemNumber'])
        block = Table([[number, stack], ['', '']], colWidths=[0.4*inch, None],
                      rowHeights=[None, answer_space])  # blank row = space to write the answer
        block.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 0),
            ('RIGHTPADDING', (0, 0), (-1, -1), 0),
            ('TOPPADDING', (0, 0), (-1, -1), 0),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
        ]))
        block.hAlign = 'LEFT'
        return block

    def _problem_flowable(self, problem_text, problem_number, vertical, width=None):
        if vertical:
            return self._vertical_problem(problem_text, problem_number)
        long_div = parse_long_division(problem_text)
        if long_div:
            return LongDivision(long_div[0], long_div[1], problem_number, VERTICAL_FONT_SIZE)
        if parse_vertical_arithmetic(problem_text) or is_short_numeric(problem_text):
            if has_fraction(problem_text):
                return MathLine(problem_text, VERTICAL_FONT_SIZE, label=problem_number)
            # Horizontal number problems match the vertical ones' size so the page reads evenly
            return Paragraph(
                f"<font name='{MATH_FONT_BOLD}' size=11>({problem_number})</font> {math_markup(problem_text)}",
                self.styles['ArithmeticHorizontal'])
        return self._worded_problem(problem_text, problem_number, width)

    def _worded_problem(self, problem_text, problem_number, width=None):
        """Number in its own column so wrapped lines stay indented; ' ; ' systems go one equation per line"""
        parts = [p for p in re.split(r'\s*;\s*', problem_text) if p.strip()]
        if len(parts) == 1 and has_fraction(problem_text):
            size = 18 if getattr(self, '_problem_style', '') == 'ProblemLarge' else 13
            return MathLine(problem_text, size, label=problem_number, label_width=0.45*inch, label_size=12)
        if len(parts) > 1:
            body = '<br/>'.join(math_markup(p) for p in parts)
        else:
            body = math_markup(problem_text)
        number_width = 0.45*inch
        content_width = (width - number_width) if width else None
        style_name = getattr(self, '_problem_style', 'Problem')
        number = Paragraph(f"<font name='{MATH_FONT_BOLD}' size=12>({problem_number})</font>", self.styles[style_name])
        row = Table([[number, Paragraph(body, self.styles[style_name])]],
                    colWidths=[number_width, content_width])
        style = [
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 0),
            ('RIGHTPADDING', (0, 0), (-1, -1), 0),
            ('TOPPADDING', (0, 0), (-1, -1), 0),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
        ]
        if len(parts) > 1:
            # a bracket line on the left groups the equations of a system
            style.append(('LINEBEFORE', (1, 0), (1, 0), 1.2, black))
            style.append(('LEFTPADDING', (1, 0), (1, 0), 6))
        row.setStyle(TableStyle(style))
        row.hAlign = 'LEFT'
        return row

    def _create_arithmetic_grid(self, problems, vertical_flags, start_number):
        """Lay out short arithmetic problems in a grid, numbered left to right"""
        usable_width = self.page_width - 1.5*inch
        # As many columns (up to 4) as the widest horizontal problem allows
        widest = max([stringWidth(f"(00) {re.sub(r'_{3,}', '_' * 6, p)}", VERTICAL_FONT, VERTICAL_FONT_SIZE)
                      for p, v in zip(problems, vertical_flags) if not v] or [0])
        columns = 4
        while columns > 2 and widest + 10 > usable_width / columns:
            columns -= 1
        cells = [self._problem_flowable(p, start_number + i, vertical_flags[i])
                 for i, p in enumerate(problems)]
        rows = [cells[i:i + columns] for i in range(0, len(cells), columns)]
        rows[-1] += [''] * (columns - len(rows[-1]))

        grid = Table(rows, colWidths=[usable_width / columns] * columns)
        grid.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 0),
            ('RIGHTPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 0.15*inch),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 0.35*inch),
        ]))
        return [grid]

    def _create_problems_section(self, problems, use_two_columns=False, level='', start_number=1,
                                 vertical_flags=None):
        """Create the problems section"""
        content = []
        if vertical_flags is None:
            vertical_flags = [False] * len(problems)

        # Sections of only arithmetic or short number problems (e.g. "56 ÷ 7 =") go in a
        # compact grid, Kumon drill style, instead of one problem per line
        if problems and all(parse_vertical_arithmetic(p) or is_short_numeric(p) for p in problems):
            return self._create_arithmetic_grid(problems, vertical_flags, start_number)

        if use_two_columns and len(problems) > 3:
            # Two column layout for advanced levels
            mid = (len(problems) + 1) // 2
            left_problems = problems[:mid]
            right_problems = problems[mid:]
            
            # Create tables for two columns
            max_problems = max(len(left_problems), len(right_problems))
            table_data = []
            
            for i in range(max_problems):
                left_cell = ""
                right_cell = ""
                
                if i < len(left_problems):
                    left_cell = self._problem_flowable(
                        left_problems[i], start_number + i, vertical_flags[i], width=3.3*inch)
                
                if i < len(right_problems):
                    right_cell = self._problem_flowable(
                        right_problems[i], start_number + len(left_problems) + i,
                        vertical_flags[mid + i], width=3.3*inch)
                
                table_data.append([left_cell, right_cell])
            
            problems_table = Table(table_data, colWidths=[3.5*inch, 3.5*inch])
            problems_table.setStyle(TableStyle([
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('LEFTPADDING', (0, 0), (-1, -1), 0),
                ('RIGHTPADDING', (0, 0), (-1, -1), 10),
                ('TOPPADDING', (0, 0), (-1, -1), 0.2*inch),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 1.0*inch),  # work space
            ]))
            content.append(problems_table)
        else:
            # Single column layout
            for i, problem in enumerate(problems):
                content.append(self._problem_flowable(problem, start_number + i, vertical_flags[i],
                                                      width=self.page_width - 1.5*inch))
                content.append(Spacer(1, 0.6*inch))
        
        return content
    
    def _format_problem(self, problem_text, problem_number):
        """Format a single problem with Kumon-style numbering"""
        return f"<b>({problem_number})</b> {problem_text}"




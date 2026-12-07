from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


OUTPUT = Path("artifacts/nexent多人协作部署与邀请码使用指南.docx")
FONT_NAME = "Arial Unicode MS"
BLACK = "000000"
ACCENT = "1F4E79"
LIGHT_BLUE = "DCE6F1"
PALE_BLUE = "F3F7FB"
LIGHT_GRAY = "D9D9D9"


def set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_borders(cell, color=LIGHT_GRAY, size="6"):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    borders = tc_pr.first_child_found_in("w:tcBorders")
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tc_pr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = "w:" + edge
        element = borders.find(qn(tag))
        if element is None:
            element = OxmlElement(tag)
            borders.append(element)
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), size)
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), color)


def set_cell_margins(cell, top=100, start=120, bottom=100, end=120):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for margin, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn("w:" + margin))
        if node is None:
            node = OxmlElement("w:" + margin)
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_cell_width(cell, width_inches):
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_w = tc_pr.find(qn("w:tcW"))
    if tc_w is None:
        tc_w = OxmlElement("w:tcW")
        tc_pr.append(tc_w)
    tc_w.set(qn("w:w"), str(int(width_inches * 1440)))
    tc_w.set(qn("w:type"), "dxa")


def set_run_font(run, size=None, bold=None, color=BLACK, italic=None):
    run.font.name = FONT_NAME
    run._element.rPr.rFonts.set(qn("w:eastAsia"), FONT_NAME)
    run.font.color.rgb = RGBColor.from_string(color)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def set_paragraph_format(paragraph, space_before=0, space_after=7, line=1.18):
    fmt = paragraph.paragraph_format
    fmt.space_before = Pt(space_before)
    fmt.space_after = Pt(space_after)
    fmt.line_spacing = line


def add_text(paragraph, text, bold=False, color=BLACK, size=10.5, italic=False):
    run = paragraph.add_run(text)
    set_run_font(run, size=size, bold=bold, color=color, italic=italic)
    return run


def add_body(doc, text, space_after=7):
    p = doc.add_paragraph(style="Body Text")
    set_paragraph_format(p, space_after=space_after)
    add_text(p, text)
    return p


def add_bullet(doc, text, level=0):
    p = doc.add_paragraph(style="List Bullet" if level == 0 else "List Bullet 2")
    set_paragraph_format(p, space_after=4)
    add_text(p, text)
    return p


def add_number(doc, text):
    p = doc.add_paragraph(style="List Number")
    set_paragraph_format(p, space_after=4)
    add_text(p, text)
    return p


def add_heading(doc, text, level=1):
    p = doc.add_paragraph(style=f"Heading {level}")
    p.paragraph_format.keep_with_next = True
    set_paragraph_format(p, space_before=13 if level == 1 else 8, space_after=5, line=1.08)
    add_text(p, text, bold=True, size=15 if level == 1 else 11.5, color=BLACK)
    return p


def add_table(doc, headers, rows, widths, font_size=9.2):
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table.style = "Table Grid"
    header_cells = table.rows[0].cells
    for i, header in enumerate(headers):
        set_cell_width(header_cells[i], widths[i])
        set_cell_shading(header_cells[i], ACCENT)
        set_cell_borders(header_cells[i])
        set_cell_margins(header_cells[i], top=115, start=125, bottom=115, end=125)
        header_cells[i].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        p = header_cells[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_paragraph_format(p, space_after=0, line=1.0)
        add_text(p, header, bold=True, color="FFFFFF", size=font_size)
    for row_index, row in enumerate(rows):
        cells = table.add_row().cells
        for i, value in enumerate(row):
            set_cell_width(cells[i], widths[i])
            set_cell_borders(cells[i])
            set_cell_margins(cells[i], top=105, start=125, bottom=105, end=125)
            cells[i].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if row_index % 2 == 1:
                set_cell_shading(cells[i], PALE_BLUE)
            p = cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            set_paragraph_format(p, space_after=0, line=1.05)
            add_text(p, str(value), size=font_size)
    doc.add_paragraph().paragraph_format.space_after = Pt(1)
    return table


def add_label_paragraph(doc, label, text):
    p = doc.add_paragraph(style="Body Text")
    set_paragraph_format(p, space_after=6)
    add_text(p, label, bold=True)
    add_text(p, text)
    return p


def configure_styles(doc):
    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = FONT_NAME
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), FONT_NAME)
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = RGBColor.from_string(BLACK)

    body = styles["Body Text"]
    body.font.name = FONT_NAME
    body._element.rPr.rFonts.set(qn("w:eastAsia"), FONT_NAME)
    body.font.size = Pt(10.5)
    body.font.color.rgb = RGBColor.from_string(BLACK)

    title = styles["Title"]
    title.font.name = FONT_NAME
    title._element.rPr.rFonts.set(qn("w:eastAsia"), FONT_NAME)
    title.font.size = Pt(23)
    title.font.bold = True
    title.font.color.rgb = RGBColor.from_string(BLACK)

    for name, size in (("Heading 1", 15), ("Heading 2", 11.5)):
        style = styles[name]
        style.font.name = FONT_NAME
        style._element.rPr.rFonts.set(qn("w:eastAsia"), FONT_NAME)
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor.from_string(BLACK)


def add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    set_run_font(run, size=9, color="666666")
    fld_char1 = OxmlElement("w:fldChar")
    fld_char1.set(qn("w:fldCharType"), "begin")
    instr_text = OxmlElement("w:instrText")
    instr_text.set(qn("xml:space"), "preserve")
    instr_text.text = "PAGE"
    fld_char2 = OxmlElement("w:fldChar")
    fld_char2.set(qn("w:fldCharType"), "end")
    run._r.append(fld_char1)
    run._r.append(instr_text)
    run._r.append(fld_char2)


def build_document():
    doc = Document()
    configure_styles(doc)
    section = doc.sections[0]
    section.top_margin = Inches(0.72)
    section.bottom_margin = Inches(0.68)
    section.left_margin = Inches(0.78)
    section.right_margin = Inches(0.78)
    section.header_distance = Inches(0.35)
    section.footer_distance = Inches(0.35)

    footer = section.footer.paragraphs[0]
    add_text(footer, "Nexent 多人协作部署与邀请码使用指南  |  ", size=8.5, color="666666")
    add_page_number(footer)

    title = doc.add_paragraph(style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.LEFT
    set_paragraph_format(title, space_after=5, line=1.0)
    add_text(title, "Nexent 多人协作部署与邀请码使用指南", bold=True, size=23)

    subtitle = doc.add_paragraph(style="Body Text")
    set_paragraph_format(subtitle, space_after=14, line=1.0)
    add_text(subtitle, "本地部署、共享实例、云服务器与内网穿透方案", size=12, color=ACCENT)

    meta = doc.add_paragraph(style="Body Text")
    set_paragraph_format(meta, space_after=13, line=1.0)
    add_text(meta, "适用对象：", bold=True, size=9.5)
    add_text(meta, "使用本地部署 Nexent 并希望与协作者共享租户、用户组和邀请码的团队。", size=9.5)

    add_heading(doc, "结论先行", 1)
    add_body(doc, "邀请码只能在创建它的 Nexent 实例中验证。两个人各自运行独立的本地部署时，双方拥有不同的 PostgreSQL、Supabase Auth、租户、用户和用户组数据；即使邀请码文字完全相同，也不会跨实例生效。")
    add_body(doc, "最稳妥的做法是选择一套 Nexent 作为共同使用的中心实例，再通过局域网、虚拟专用网络、内网穿透或云服务器，让协作者访问这套实例。网络打通只是访问手段，真正关键是注册请求必须到达创建邀请码的那套后端。")

    add_heading(doc, "邀请码为什么会报错", 1)
    add_bullet(doc, "邀请码会写入创建者实例的 tenant_invitation_code_t 表。注册时，当前页面对应的后端只查询自己的数据库，不会向另一套 Nexent 实例查询。")
    add_bullet(doc, "localhost 只代表当前电脑。协作者访问自己的 localhost 时，访问的是他自己的实例，而不是你的实例。")
    add_bullet(doc, "邀请码主要用于注册新用户。注册成功后，系统才会根据邀请码中的租户和 group_ids 建立关系并加入用户组；它不是两套独立实例之间的通用组邀请协议。")
    add_bullet(doc, "邀请码还必须处于 IN_USE 状态，未达到 capacity，且没有过期。默认 capacity 通常是 1，成功使用一次后可能变为 RUN_OUT。")
    add_bullet(doc, "如果协作者已经在自己的实例注册过账号，该账号不能直接加入你实例中的用户组。应让他在你的实例重新注册，或在你的实例中由管理员手动添加成员。")

    add_heading(doc, "方案总览", 1)
    overview_rows = [
        ("局域网直连", "同一办公室或同一 Wi-Fi", "访问你的局域网 IP 和 Web 端口", "最简单，成本低；只适合同一局域网"),
        ("Tailscale ZeroTier WireGuard", "跨网络长期协作", "通过虚拟局域网 IP 或域名访问", "不必开放公网端口，安全性和易用性较好"),
        ("Cloudflare Tunnel 等", "希望浏览器直接访问", "使用 HTTPS 公网域名转发到本地", "部署方便；依赖第三方并需确认长连接能力"),
        ("FRP 加云服务器", "有 VPS 且希望自主管理", "云服务器转发到本地 Nexent", "灵活稳定，但需要维护服务端和客户端"),
        ("直接部署到云服务器", "长期多人使用", "通过域名 HTTPS 访问云端实例", "最稳定；需要服务器、备份和安全维护"),
        ("路由器端口映射 DDNS", "拥有公网 IP 并自行维护", "域名映射到本地主机", "成本低，但公网暴露风险较高"),
        ("SSH 临时端口转发", "临时演示或调试", "通过 SSH 隧道访问", "安全且临时，不适合长期多人协作"),
        ("两套独立实例", "必须隔离数据", "各自访问自己的实例", "当前没有内置跨实例加入用户组的能力"),
    ]
    add_table(doc, ["方案", "适用场景", "访问方式", "特点与注意事项"], overview_rows, [1.05, 1.35, 1.55, 2.45], 8.5)

    add_heading(doc, "方案一 局域网直连", 1)
    add_body(doc, "在你的电脑或服务器上运行 Nexent，让协作者访问你的局域网地址。例如仓库 Compose 中常见的 Web 端口是 3000，实际端口以你的部署映射为准。访问地址可以是 http://192.168.1.20:3000。")
    add_bullet(doc, "确认 Web 服务监听 0.0.0.0，而不是只监听 127.0.0.1。")
    add_bullet(doc, "在操作系统防火墙中放行 Web 端口。")
    add_bullet(doc, "只开放 Web 入口，不要把 PostgreSQL、Redis、MinIO 或 Elasticsearch 暴露给协作者。")
    add_bullet(doc, "协作者必须在你的地址打开注册页，再输入邀请码。")

    add_heading(doc, "方案二 虚拟专用网络", 1)
    add_body(doc, "如果你们不在同一局域网，Tailscale、ZeroTier 或自建 WireGuard 通常是小团队长期协作的优先选择。你的 Nexent 仍然只部署一套，两台电脑加入同一个虚拟网络，协作者通过你的虚拟网络地址访问。")
    add_bullet(doc, "不需要把 Nexent Web 端口直接暴露到公网。")
    add_bullet(doc, "可以限制哪些成员能访问你的主机。")
    add_bullet(doc, "需要为团队成员安装客户端或配置 VPN。")
    add_bullet(doc, "如果需要稳定域名，可以结合 MagicDNS、内网 DNS 或内部反向代理。")

    add_heading(doc, "方案三 内网穿透", 1)
    add_body(doc, "Cloudflare Tunnel、cpolar、ngrok 等可以为本地 Nexent 提供一个公网 HTTPS 地址。隧道程序运行在你的 Nexent 主机上，把公网请求转发到本地 Web 端口。")
    add_bullet(doc, "Cloudflare Tunnel 更适合绑定自己的域名并长期使用；ngrok 和 cpolar 更适合临时测试。")
    add_bullet(doc, "确认隧道支持 WebSocket、长连接和流式请求，否则部分运行或实时功能可能异常。")
    add_bullet(doc, "隧道只转发 Web 入口，不要转发数据库、Redis、MinIO 等内部端口。")
    add_bullet(doc, "使用 HTTPS，并尽可能增加 Cloudflare Access、SSO、IP 白名单或其他访问控制。")
    add_bullet(doc, "如果使用 OAuth、邮件验证或反向代理，需要将站点外部地址配置为实际公网域名。")

    add_heading(doc, "方案四 FRP 加云服务器", 1)
    add_body(doc, "如果你有一台 VPS，可以让 VPS 运行 FRP 服务端，你的 Nexent 主机运行 FRP 客户端。协作者访问云服务器域名，流量通过 FRP 隧道到达本地 Nexent。")
    add_bullet(doc, "适合已有 VPS、希望自己控制域名和网络策略的团队。")
    add_bullet(doc, "需要维护 FRP 配置、HTTPS、云服务器防火墙和服务自启动。")
    add_bullet(doc, "云服务器只承担转发或反向代理，不应成为数据库密码和密钥的暴露点。")

    add_heading(doc, "方案五 直接部署到云服务器", 1)
    add_body(doc, "对于长期多人协作，直接把一套 Nexent 部署到云服务器，并通过域名和 HTTPS 访问，通常是最稳定的方案。你和协作者都使用同一个云端实例，因此邀请码、租户、用户组和用户数据天然一致。")
    add_bullet(doc, "开放 80 和 443，SSH 仅允许必要的管理来源。")
    add_bullet(doc, "为 PostgreSQL、MinIO 和其他持久化数据配置数据卷和定期备份。")
    add_bullet(doc, "使用强密码，及时更新 Nexent、Docker 镜像和系统安全补丁。")
    add_bullet(doc, "不要把数据库、Redis、MinIO、Elasticsearch 端口直接暴露到公网。")

    add_heading(doc, "方案六 端口映射与 DDNS", 1)
    add_body(doc, "如果你的办公室或家庭网络拥有公网 IP，也可以使用路由器端口映射和 DDNS。建议只将 443 转发到反向代理，再由反向代理转发到 Nexent Web。")
    add_bullet(doc, "先确认运营商没有使用 CGNAT，否则入站连接可能无法建立。")
    add_bullet(doc, "必须使用 HTTPS、强密码和访问控制。")
    add_bullet(doc, "这种方式适合有网络运维经验的用户，不建议直接裸露 Nexent 内部端口。")

    add_heading(doc, "方案七 SSH 临时端口转发", 1)
    add_body(doc, "临时演示或调试时，可以通过 SSH 把协作者的访问转发到你的 Nexent Web 端口。它不需要公开 Web 端口，但要求协作者能够建立 SSH 连接，并且隧道会话需要保持。")
    add_bullet(doc, "适合一次性演示、故障排查和短期访问。")
    add_bullet(doc, "不适合多人长期使用，也不适合作为正式生产入口。")

    add_heading(doc, "两套独立部署时能做什么", 1)
    add_body(doc, "如果你们必须保留两套完全独立的本地部署，当前 Nexent 没有内置的跨实例用户、租户和用户组同步机制。以下做法不能解决问题：只复制邀请码文字、只复制用户组名称、只让两台电脑能够互相 ping 通。")
    add_bullet(doc, "让协作者改为使用你的共享实例。")
    add_bullet(doc, "在你的实例中创建他的账号并手动加入用户组。")
    add_bullet(doc, "将 Nexent 统一部署到局域网服务器、云服务器或 VPN 可达的主机。")
    add_bullet(doc, "如果确实需要跨实例协作，只能另行开发账号、租户、组和资源同步或联邦能力。")

    add_heading(doc, "推荐选择", 1)
    recommendation_rows = [
        ("同一办公室或同一家庭网络", "局域网直连", "最快完成部署，适合测试和小范围使用"),
        ("不同网络的小团队长期协作", "Tailscale 或 WireGuard", "安全，不必把服务直接暴露到公网"),
        ("希望协作者只用浏览器访问", "Cloudflare Tunnel", "使用 HTTPS 域名，降低客户端配置成本"),
        ("已有 VPS 并希望自主管理", "FRP 或直接部署云端", "根据运维能力选择转发或整体迁移"),
        ("正式长期使用", "直接部署到云服务器", "稳定性、可用性和备份能力最好"),
        ("临时演示", "SSH 隧道或 ngrok", "临时使用后及时关闭访问"),
    ]
    add_table(doc, ["你的场景", "建议方案", "原因"], recommendation_rows, [2.0, 1.55, 2.85], 9.0)

    add_heading(doc, "统一实施流程", 1)
    add_number(doc, "先确定一套 Nexent 作为中心实例。不要让两套独立实例分别承担同一个团队的用户和用户组。")
    add_number(doc, "通过局域网、VPN、内网穿透或云服务器，让协作者能够打开中心实例的 Web 地址。")
    add_number(doc, "在管理员实例中创建 USER_INVITE 邀请码，选择目标用户组，并设置足够的 capacity。")
    add_number(doc, "确认邀请码状态为 IN_USE，使用次数没有超过 capacity，且没有过期。")
    add_number(doc, "让协作者在中心实例的注册页面注册，而不是在自己的 localhost 页面注册。")
    add_number(doc, "注册完成后，让协作者登录同一个中心实例，检查用户组成员列表。")
    add_number(doc, "如果协作者已经拥有中心实例账号，直接由管理员在中心实例中手动添加到用户组，不要重复使用注册邀请码。")

    add_heading(doc, "故障排查清单", 1)
    troubleshooting_rows = [
        ("协作者访问的地址", "必须是你的服务器地址、VPN 地址、隧道域名或云服务器域名；不能是协作者自己的 localhost"),
        ("注册请求主机名", "浏览器开发者工具中的 POST /api/user/signup 请求主机必须指向中心实例"),
        ("邀请码状态", "管理员实例中应为 IN_USE，使用次数小于 capacity，且没有过期"),
        ("邀请码类型", "普通成员使用 USER_INVITE；DEV_INVITE 和 ADMIN_INVITE 会产生不同角色语义"),
        ("目标用户组", "创建邀请码时应选择目标 group_ids；为空时可能只创建租户关系而不加入组"),
        ("账号是否已存在", "已有账号不能用注册邀请码替代手动加入组流程"),
        ("版本与迁移", "两边版本不一致或中心实例未执行相关数据库迁移时，应先统一版本"),
        ("后端日志", "如果中心实例没有收到注册请求，问题在访问地址、端口、防火墙或隧道；如果收到请求再检查邀请码状态"),
    ]
    add_table(doc, ["检查项", "判断标准"], troubleshooting_rows, [1.45, 4.95], 9.0)

    add_heading(doc, "安全注意事项", 1)
    add_bullet(doc, "邀请码不是唯一的安全边界。公网访问时仍应使用 HTTPS、强密码和必要的额外访问控制。")
    add_bullet(doc, "邀请码泄露后应立即删除或降低可用性，并重新生成新的邀请码。")
    add_bullet(doc, "不要通过隧道或端口映射公开 PostgreSQL、Redis、MinIO、Elasticsearch 和 Supabase 数据库端口。")
    add_bullet(doc, "长期部署应配置数据卷、备份、监控和服务自动重启。")
    add_bullet(doc, "如果使用反向代理或隧道，确认支持 WebSocket、长连接和流式响应。")

    add_heading(doc, "最终建议", 1)
    add_body(doc, "如果你们只是两三个人协作，优先选择一套中心 Nexent，并使用 Tailscale 或局域网直连；如果希望协作者只通过浏览器访问，则使用 Cloudflare Tunnel；如果是长期正式使用，则直接部署到云服务器并绑定 HTTPS 域名。")
    add_body(doc, "无论使用哪种方案，邀请码必须在创建它的中心实例上使用。两套独立本地部署之间，单靠邀请码或网络互通不能完成加入用户组。")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUTPUT)
    return OUTPUT


if __name__ == "__main__":
    path = build_document()
    print(path.resolve())

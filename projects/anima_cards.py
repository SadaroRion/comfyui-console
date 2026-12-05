"""角色卡数据（内置，不依赖外部脚本）。

每个角色两段：
  shape  = 脸 / 发型 / 眼睛 / 耳 / 尾 / 身材（换装时不动）
  outfit = 头饰 / 衣服 / 裙 / 袜 / 鞋 / 配饰（换装时整体替换）

前面 8 个是 AI 娘（带角色触发词，配 anima LoRA 用）；
后面 8 个是通用美少女（不带触发词，纯外形描述，任何动漫基座都能画）。

想加角色：往 CHARS 里加一项，键名就是界面上显示的名字。
"""

CHARS = {'deepseek': {'shape': 'deepseek, 1girl, solo, blue hair, gradient hair, very long hair, wavy '
                       'hair, ahoge, blue eyes, fins, cetacean tail, medium breasts',
              'outfit': 'maid headdress, blue ribbon, white blouse, frilled collar, black bowtie, '
                        'blue gem, blue corset, buttons, white detached sleeves, maid apron, '
                        'whale, blue skirt, blue overskirt, gold embroidery, white pantyhose, blue '
                        'mary janes'},
 'qwen': {'shape': 'qwen, 1girl, solo, blue hair, very long hair, single braid, purple eyes, '
                   'medium breasts',
          'outfit': 'mini hat, hat ornament, braid bow, blue tassel, gold earrings, white mandarin '
                    'collar shirt, china dress, chinese knot, blue purple shawl, wide sleeves, '
                    'blue gem pendant, white gloves, white long skirt, blue purple overskirt, blue '
                    'high heels, anklet'},
 'glm': {'shape': 'glm, 1girl, solo, black hair, very long hair, black eyes, fox ears, fox tail, '
                  'small breasts',
         'outfit': 'sleep mask, Z hair ornament, hair bell, white lace headdress, tassel, white '
                   'blouse, frilled sleeves, frilled collar, black ribbon, black corset, white '
                   'gem, chain, black long skirt, frills, white pleated skirt, white lace-up '
                   'boots, black toe'},
 'kimi': {'shape': 'kimi, 1girl, solo, grey hair, light blue hair, gradient hair, very long hair, '
                   'blue eyes, medium breasts',
          'outfit': 'white frilled headdress, navy hair bow, silver crescent, rainbow triangle, '
                    'musical note, K hair ornament, white high-collar blouse, collar, K pendant, '
                    'silver chain, star print, cape, frilled skirt, rainbow, book pendant, flute, '
                    'white pantyhose, navy mary janes'},
 'gpt': {'shape': 'gpt, 1girl, solo, white hair, very long hair, ahoge, purple eyes, dragon horns, '
                  'dragon wings, dragon tail, scales, medium breasts',
         'outfit': 'flower knot, tassel, earrings, white dress, off shoulder, bare shoulders, gem, '
                   'detached sleeves, long dress, side slit, frills, white high heels, tassel '
                   'anklet'},
 'claude': {'shape': 'claude, 1girl, solo, orange hair, very long hair, orange eyes, medium '
                     'breasts',
            'outfit': 'flower hair ornament, hair ribbon, tassel earrings, white frilled blouse, '
                      'collar, ascot, flower brooch, capelet, belt, gold chain, gold tassel, '
                      'floral print, white long skirt, black overskirt, orange overskirt, '
                      'embroidery, frills, white lace-up boots'},
 'gemini': {'shape': 'gemini, 1girl, solo, blue hair, purple hair, gradient hair, very long hair, '
                     'hair bun, double bun, ahoge, heterochromia, red eyes, yellow eyes, cat ears, '
                     'cat tail, small breasts',
            'outfit': 'star hair ornament, star earrings, crop top, star ornament, white wide '
                      'sleeves, purple belt, shorts, frills, star thigh strap, white loose socks, '
                      'purple platform footwear'},
 'grok': {'shape': 'grok, 1girl, solo, blonde hair, very long hair, twintails, ahoge, blue eyes, '
                   'slit pupils, pointy ears, fangs, vampire, medium breasts',
          'outfit': 'black crown, gold crescent, gold ring, bat wings, black hair bow, black '
                    'dress, wine red high collar, black lace choker, off shoulder, gold chain, '
                    'high-low skirt, red lining, frills, thigh strap, black pantyhose, black mary '
                    'janes'},
 '黑长直': {'shape': '1girl, solo, long straight black hair, black eyes, fair skin, slender, natural '
                  'light smile',
         'outfit': 'black dress, white collar, long sleeves, black shoes'},
 '金发双马尾': {'shape': '1girl, solo, blonde hair, twintails, blue eyes, bright eyes, cheerful',
           'outfit': 'white blouse, plaid skirt, ribbon, knee socks, loafers'},
 '银发三无': {'shape': '1girl, solo, silver hair, long hair, blue eyes, expressionless, pale skin, '
                   'quiet',
          'outfit': 'black dress, white frilled collar, long sleeves, black boots'},
 '粉发元气': {'shape': '1girl, solo, pink hair, twin braids, red eyes, wide smile, energetic',
          'outfit': 'sporty jacket, t-shirt, pleated skirt, sneakers'},
 '红发御姐': {'shape': '1girl, solo, red hair, wavy hair, mature female, tall, amber eyes, confident '
                   'smile',
          'outfit': 'white blouse, black pencil skirt, blazer, heels'},
 '短发运动系': {'shape': '1girl, solo, short hair, brown hair, brown eyes, sporty, fit body',
           'outfit': 'hoodie, shorts, sports shoes, wristband'},
 '白毛娇小': {'shape': '1girl, solo, white hair, long hair, petite, red eyes, soft expression, fair '
                   'skin',
          'outfit': 'white dress, frilled hem, white socks, mary janes'},
 '紫发兽耳': {'shape': '1girl, solo, purple hair, medium hair, animal ears, tail, violet eyes, playful',
          'outfit': 'hoodie dress, thighhighs, sneakers, choker'}}

import json
t = json.load(open('data/apply_targets.json', encoding='utf-8'))
li = [x for x in t if 'linkedin' in x.get('url', '')]
print('Total targets:', len(t))
print('LinkedIn targets:', len(li))
for x in sorted(li, key=lambda x: -x['score'])[:20]:
    print(' [%s] %s | %s' % (x['score'], x['title'][:50], x['apply_status']))

import { motion } from 'framer-motion';
import { useKiosk } from '../state';
import { Header, Screen } from '../ui';

export function Categories() {
  const { state, dispatch, go } = useKiosk();
  const catalog = state.catalog;
  const cats = (catalog?.categories ?? []).filter((c) => (c.garment_count ?? 0) > 0);
  const coverFor = (catId: number) => catalog?.garments.find((g) => g.category_id === catId)?.variants[0]?.image_url;

  return (
    <Screen>
      <Header title="What would you like to try?" subtitle="Choose a category from our collection." onBack={() => go('capture')} step="Step 2 of 3" />
      <div className="no-scrollbar mt-[48px] grid flex-1 auto-rows-[420px] grid-cols-2 gap-8 overflow-y-auto px-[72px] pb-[80px]" data-testid="categories">
        {cats.map((c, i) => (
          <motion.button
            key={c.id}
            type="button"
            className="group relative overflow-hidden rounded-[36px] border-2 border-line bg-panel text-left active:scale-[0.98]"
            onClick={() => dispatch({ type: 'category', category: c })}
            initial={{ opacity: 0, y: 30 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: i * 0.05 }}
          >
            {coverFor(c.id) && <img src={coverFor(c.id)} alt="" className="absolute inset-0 h-full w-full object-contain p-8 opacity-90" />}
            <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-ink via-ink/85 to-transparent px-9 pt-24 pb-8">
              <div className="font-display text-[50px]">{c.name}</div>
              <div className="text-[26px] text-mute">
                {c.garment_count} {c.garment_count === 1 ? 'style' : 'styles'}
              </div>
            </div>
          </motion.button>
        ))}
        {cats.length === 0 && <p className="col-span-2 text-[32px] text-mute">The catalogue is empty. Please ask a member of staff.</p>}
      </div>
    </Screen>
  );
}

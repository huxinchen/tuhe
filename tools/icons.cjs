const icons=require('lucide');
const fs=require('node:fs');
const list='Check CheckCheck ChevronDown ChevronUp ChevronLeft ChevronRight ArrowRight ArrowLeft FolderOpen FolderOutput Download ScanLine CircleHelp ShieldCheck FileSpreadsheet Images Plus Search ListFilter FileImage ImageOff X Maximize2 RefreshCw ArrowRightLeft Copy ImagePlus CircleCheck CircleAlert TriangleAlert Info FileSearch FolderSearch PackageCheck ScanText Palette Box WandSparkles ScanEye Sparkles Files RotateCcw ClipboardCopy Flag LayoutGrid FolderPlus MousePointerClick CircleDashed Eye ArrowUpRight ListChecks Settings2 LoaderCircle Trash2 FileCheck2'.split(' ');
const output={};
for(const name of list){
 const icon=icons[name];if(!icon)throw Error(name);
 output[name]=icon[2].map(([tag,attrs])=>'<'+tag+' '+Object.entries(attrs).map(([k,v])=>k+'="'+v+'"').join(' ')+'/>').join('');
}
fs.writeFileSync('static/icons.js','const ICONS='+JSON.stringify(output));
fs.mkdirSync('licenses',{recursive:true});
fs.copyFileSync('node_modules/lucide/LICENSE','licenses/Lucide.txt');

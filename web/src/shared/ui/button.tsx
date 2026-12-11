import { Button as ButtonPrimitive } from '@base-ui/react/button'
import { cva, type VariantProps } from 'class-variance-authority'
import { cn } from 'cn'

const buttonVariants = cva(
	"group/button inline-flex shrink-0 items-center justify-center rounded-2xl border-2 border-transparent text-base font-bold whitespace-nowrap transition-[translate,box-shadow,background-color] outline-none select-none focus-visible:ring-3 focus-visible:ring-ring/40 disabled:pointer-events-none disabled:opacity-50 [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-5",
	{
		variants: {
			variant: {
				default:
					'border-0 bg-primary pb-1 text-primary-foreground shadow-[inset_0_-4px_0_var(--primary-edge)] active:translate-y-0.5 active:pb-0.5 active:shadow-[inset_0_-2px_0_var(--primary-edge)]',
				outline:
					'border-border hover:bg-muted active:bg-muted aria-expanded:bg-muted',
				secondary:
					'bg-secondary text-secondary-foreground hover:bg-[color-mix(in_oklab,var(--secondary),var(--foreground)_7%)] active:bg-[color-mix(in_oklab,var(--secondary),var(--foreground)_10%)] aria-expanded:bg-[color-mix(in_oklab,var(--secondary),var(--foreground)_7%)]',
				ghost: 'hover:bg-muted active:bg-muted aria-expanded:bg-muted',
				destructive:
					'border-0 bg-destructive text-on-status active:translate-y-0.5',
				'destructive-outline':
					'border-destructive/40 text-destructive hover:bg-destructive/10 active:bg-destructive/10',
				link: 'border-0 text-primary underline decoration-primary/40 underline-offset-4 hover:decoration-primary',
			},
			size: {
				default: 'h-12 gap-2 px-5',
				lg: 'h-14 gap-2 px-6 text-lg',
				icon: 'size-11 rounded-xl',
			},
		},
		defaultVariants: {
			variant: 'default',
			size: 'default',
		},
	},
)

function Button({
	className,
	variant = 'default',
	size = 'default',
	...props
}: ButtonPrimitive.Props & VariantProps<typeof buttonVariants>) {
	return (
		<ButtonPrimitive
			data-slot='button'
			className={cn(buttonVariants({ variant, size, className }))}
			{...props}
		/>
	)
}

export { Button }

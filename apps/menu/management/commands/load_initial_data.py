from django.core.management.base import BaseCommand
from django.db import transaction
from apps.menu.models import Category, MenuItem
from apps.inventory.models import Ingredient, Recipe
from apps.authentication.models import User


class Command(BaseCommand):
    help = 'Load initial data for Amaya POS'

    def handle(self, *args, **options):
        self.stdout.write('Loading initial data...')

        with transaction.atomic():
            # Create categories
            self.stdout.write('Creating categories...')
            categories = {
                'Steaks': Category.objects.get_or_create(name='Steaks', defaults={'display_order': 1})[0],
                'Burgers': Category.objects.get_or_create(name='Burgers', defaults={'display_order': 2})[0],
                'Seafood': Category.objects.get_or_create(name='Seafood', defaults={'display_order': 3})[0],
                'Sides': Category.objects.get_or_create(name='Sides', defaults={'display_order': 4})[0],
                'Sheesha': Category.objects.get_or_create(name='Sheesha', defaults={'display_order': 5})[0],
                'Others': Category.objects.get_or_create(name='Others', defaults={'display_order': 6})[0],
            }

            # Create ingredients
            self.stdout.write('Creating ingredients...')
            ingredients = {
                'beef': Ingredient.objects.get_or_create(
                    name='Beef',
                    defaults={
                        'current_stock': 10000,
                        'minimum_stock': 2000,
                        'unit': Ingredient.Unit.GRAM,
                        'cost_per_unit': 0.02
                    }
                )[0],
                'chicken': Ingredient.objects.get_or_create(
                    name='Chicken',
                    defaults={
                        'current_stock': 15000,
                        'minimum_stock': 3000,
                        'unit': Ingredient.Unit.GRAM,
                        'cost_per_unit': 0.015
                    }
                )[0],
                'fish': Ingredient.objects.get_or_create(
                    name='Fish',
                    defaults={
                        'current_stock': 5000,
                        'minimum_stock': 1000,
                        'unit': Ingredient.Unit.GRAM,
                        'cost_per_unit': 0.025
                    }
                )[0],
                'fries': Ingredient.objects.get_or_create(
                    name='Fries',
                    defaults={
                        'current_stock': 8000,
                        'minimum_stock': 2000,
                        'unit': Ingredient.Unit.GRAM,
                        'cost_per_unit': 0.005
                    }
                )[0],
                'pasta': Ingredient.objects.get_or_create(
                    name='Pasta',
                    defaults={
                        'current_stock': 5000,
                        'minimum_stock': 1000,
                        'unit': Ingredient.Unit.GRAM,
                        'cost_per_unit': 0.01
                    }
                )[0],
                'prawns': Ingredient.objects.get_or_create(
                    name='Prawns',
                    defaults={
                        'current_stock': 3000,
                        'minimum_stock': 500,
                        'unit': Ingredient.Unit.GRAM,
                        'cost_per_unit': 0.04
                    }
                )[0],
                'cheese': Ingredient.objects.get_or_create(
                    name='Cheese',
                    defaults={
                        'current_stock': 2000,
                        'minimum_stock': 500,
                        'unit': Ingredient.Unit.GRAM,
                        'cost_per_unit': 0.03
                    }
                )[0],
                'milk': Ingredient.objects.get_or_create(
                    name='Milk',
                    defaults={
                        'current_stock': 10,
                        'minimum_stock': 2,
                        'unit': Ingredient.Unit.LITER,
                        'cost_per_unit': 1.5
                    }
                )[0],
                'sheesha_tobacco': Ingredient.objects.get_or_create(
                    name='Sheesha Tobacco',
                    defaults={
                        'current_stock': 2000,
                        'minimum_stock': 500,
                        'unit': Ingredient.Unit.GRAM,
                        'cost_per_unit': 0.1
                    }
                )[0],
            }

            # Menu items with recipes (from prompt.md)
            menu_data = [
                # Steaks
                ('Beef Steak', 'Steaks', 25.00, {'beef': 300}),
                ('Chicken Steak', 'Steaks', 20.00, {'chicken': 300}),
                
                # Main Dishes (categorized as Steaks for variety)
                ('Dynamite Chicken', 'Steaks', 18.00, {'chicken': 200}),
                ('Chicken Chilli Dry', 'Steaks', 19.00, {'chicken': 250}),
                ('Beef Chilli Dry', 'Steaks', 22.00, {'beef': 250}),
                
                # Wings and Fingers
                ('Chicken Wings (6pc)', 'Sides', 15.00, {'chicken': 200, 'fries': 100}),
                ('Chicken Fingers', 'Sides', 14.00, {'chicken': 150}),
                
                # Burgers
                ('Chicken Burger', 'Burgers', 12.00, {'chicken': 150, 'fries': 100}),
                ('Beef Burger', 'Burgers', 14.00, {'beef': 200}),
                
                # Seafood
                ('Fish & Chips', 'Seafood', 16.00, {'fish': 250}),
                ('Fish Fingers', 'Seafood', 15.00, {'fish': 250}),
                ('Prawns', 'Seafood', 22.00, {'prawns': 200}),
                
                # Sides
                ('Plain Fries', 'Sides', 5.00, {'fries': 250}),
                ('Pasta', 'Sides', 12.00, {'pasta': 150}),
                
                # Others
                ('Slice Cheese', 'Others', 2.00, {'cheese': 20}),
                ('Milk', 'Others', 3.00, {'milk': 0.167}),
            ]

            self.stdout.write('Creating menu items and recipes...')
            for item_name, category_name, price, recipe in menu_data:
                menu_item, created = MenuItem.objects.get_or_create(
                    name=item_name,
                    defaults={
                        'category': categories[category_name],
                        'price': price
                    }
                )
                
                if created:
                    # Create recipes
                    for ingredient_key, quantity in recipe.items():
                        Recipe.objects.get_or_create(
                            menu_item=menu_item,
                            ingredient=ingredients[ingredient_key],
                            defaults={'quantity_needed': quantity}
                        )
                    self.stdout.write(f'  Created: {item_name}')

            # Create sheesha flavors
            sheesha_flavors = [
                'Apple', 'Mint', 'Grape', 'Watermelon', 'Double Apple',
                'Blueberry', 'Lemon', 'Orange', 'Peach'
            ]
            
            for flavor in sheesha_flavors:
                item_name = f'Sheesha - {flavor}'
                menu_item, created = MenuItem.objects.get_or_create(
                    name=item_name,
                    defaults={
                        'category': categories['Sheesha'],
                        'price': 15.00
                    }
                )
                
                if created:
                    Recipe.objects.get_or_create(
                        menu_item=menu_item,
                        ingredient=ingredients['sheesha_tobacco'],
                        defaults={'quantity_needed': 16.66}
                    )
                    self.stdout.write(f'  Created: {item_name}')

            # Create default admin user if doesn't exist
            if not User.objects.filter(username='admin').exists():
                self.stdout.write('Creating admin user...')
                User.objects.create_superuser(
                    username='admin',
                    email='admin@amaya.local',
                    password='admin123',
                    first_name='Admin',
                    last_name='User',
                    role=User.Role.ADMIN
                )
                self.stdout.write('  Username: admin, Password: admin123')

        self.stdout.write(self.style.SUCCESS('Initial data loaded successfully!'))

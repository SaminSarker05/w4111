"""
Columbia's COMS W4111.001 Introduction to Databases
Example Webserver
To run locally:
    python server.py
Go to http://localhost:8111 in your browser.
A debugger such as "pdb" may be helpful for debugging.
Read about it online.
"""

import os
from sqlalchemy import *
from sqlalchemy.pool import NullPool
from flask import Flask, request, render_template, g, redirect, Response, session        # g is a namespace object storing global data/context
from datetime import datetime
import math


tmpl_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'templates')
app = Flask(__name__, template_folder=tmpl_dir)

app.secret_key = 'very_SECRET_key_ln22col42spaces4utf8crlfpoopoo'

# database credentials and URI to connect to postgresql database
DATABASE_USERNAME = "ss7373"
DATABASE_PASSWRD = "392982"
DATABASE_HOST = "34.148.223.31"
DATABASEURI = f"postgresql://{DATABASE_USERNAME}:{DATABASE_PASSWRD}@{DATABASE_HOST}/proj1part2"

# creates database engine that knows how to connect to the URI above
engine = create_engine(DATABASEURI)

# example of running queries in your database
with engine.connect() as conn:
    create_table_command = ""


#
# flask middleware
#
@app.before_request
def before_request():
    # make sure user is logged in; otherwise redirect to login page
    exempt = ['login', 'register', 'admin_login']
    if 'user_id' not in session and request.endpoint not in exempt:
        print("hereee", request.endpoint)
        print(session)
        return redirect('/login')

    try:
        # setup g object before each request to refer to database connection
        g.conn = engine.connect()
    except:
        print("uh oh, problem connecting to database")
        import traceback; traceback.print_exc()
        g.conn = None


@app.teardown_request
def teardown_request(exception):
    try:
        # close connection after each request
        g.conn.close()
    except Exception as e:
        pass


#
# admin mode: add new store
#
@app.route('/add_store', methods=['POST'])
def add_store():
    if not session.get('admin'):
        return redirect('/')
    
    # fetch id of last review to generate next review_id; since review_id not serial datatype
    query = f"""
                select max(store_id)
                from coffeeshop;
            """
    cursor = g.conn.execute(text(query))
    last_store_id = cursor.fetchone()[0]

    store_id = last_store_id + 1

    store_name = request.form.get('store_name')
    address = request.form.get('address')
    email = session.get('user_email')
    phone = request.form.get('phone')
    open_time = request.form.get('open_time')
    close_time = request.form.get('close_time')
    latitude = request.form.get('latitude')
    longitude = request.form.get('longitude')

    query = f"""
                insert into coffeeshop(store_id, store_name, address, email, phone, open_time, close_time, latitude, longitude)
                values({store_id}, '{store_name}', '{address}', '{email}', '{phone}', '{open_time}', '{close_time}', {latitude}, {longitude});
            """
    
    g.conn.execute(text(query))
    g.conn.commit()

    return redirect('/')


#
# home page: show all coffee shops in database with search bar and preference options
#
@app.route('/')
def home():
    # use jinja templates to dynammicaly generate HTML
    context = {}

    # fetch all store data and use aggregate function to calculate rating
    query = """
                select cs.store_id, store_name, address, open_time, close_time, phone, avg(r.rating) as avg_rating
                from coffeeshop as cs
                left join review as r on cs.store_id=r.store_id
                group by cs.store_id, store_name, address, open_time, close_time, phone;
            """
    cursor = g.conn.execute(text(query))
    shops = cursor.fetchall()

    # get top 5 people with most store visits
    query = f"""
                select c.customer_id, c.first_name, count(v.visit_id) as total_visits
                from visited as v
                join customer as c on c.customer_id=v.customer_id
                group by c.customer_id, c.first_name
                order by total_visits desc
                limit 5;
            """
    cursor = g.conn.execute(text(query))
    total_visits = cursor.fetchall()

    if session.get('admin'):
        query = f"""
                select cs.store_id, cs.store_name, cs.address, cs.open_time, cs.close_time, cs.phone
                from coffeeshop as cs
                join customer as c on cs.email=c.email
                where c.email='{session.get('user_email')}';
            """
        cursor = g.conn.execute(text(query))
        context['admin_stores'] = cursor.fetchall()

    context["visits_leaderboard"] = total_visits
    context["shops"] = shops

    return render_template("home.html", **context)


#
# helper function to find nearby shops based on distance between lat/long coordinates
# adopted from https://community.esri.com/t5/coordinate-reference-systems-blog/distance-on-a-sphere-the-haversine-formula/ba-p/902128
#
def haversine(lat1, lon1, lat2, lon2):
    R = 6371000  # radius of earth
    phi_1 = math.radians(lat1)
    phi_2 = math.radians(lat2)

    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = math.sin(delta_phi / 2.0) ** 2 + math.cos(phi_1) * math.cos(phi_2) * math.sin(delta_lambda / 2.0) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    distance = (R * c) / 1000.0

    # return distance in km
    return distance


#
# search page
#
@app.route('/search', methods=['GET', 'POST'])
def search():
    if request.method == 'POST':
        menu_item = request.form.get('menu_item')
        amenity = request.form.get('amenity')
        rating = request.form.get('rating')

        latitude = request.form.get('latitude')
        longitude = request.form.get('longitude')
        radius = request.form.get('radius')

        name_search = request.form.get('name_search')
        open_now = request.form.get('open_now')

        min_price = request.form.get('min_price')
        max_price = request.form.get('max_price')

        # clase where 1=1 starts chain of predicates on query
        query = """
                    select distinct cs.store_id, cs.store_name, cs.address, cs.latitude, cs.longitude, 
                        avg(r.rating) as avg_rating,
                        min(m.price) AS min_price,
                        max(m.price) AS max_price
                    from coffeeshop as cs
                    left join has_menu as hm on cs.store_id=hm.store_id
                    left join menuitem as m on hm.menu_id=m.menu_id
                    left join review as r on cs.store_id=r.store_id
                    left join has_amenities as ha on cs.store_id=ha.store_id
                    left join amenity a on ha.amenity_id=a.amenity_id
                    where 1=1
                """

        # case unsensitive searches using ilike
        if name_search:
            query += f" and cs.store_name ilike '%{name_search}%'"
        
        if amenity:
            query += f" and a.amenity_name ilike '%{amenity}%'"
        
        if menu_item:
            query += f" and m.item_name ilike '%{menu_item}%'"
        
        if open_now == 'on':
            current_time = datetime.now().time().strftime('%H:%M:%S')
            query += f" and cs.open_time <= '{current_time}' and cs.close_time > '{current_time}'"

        # add group by clause before rating specification to follow query hierarchy
        query += " group by cs.store_id, cs.store_name, cs.address, cs.latitude, cs.longitude"

        if rating:
            query += f" having avg(r.rating) >= {rating}"
        else:
            query += f" having 1=1"

        if min_price:
            query += f" and min(m.price) >= {min_price}"
        
        if max_price:
            query += f" and max(m.price) <= {max_price}"

        cursor = g.conn.execute(text(query))
        shops = cursor.fetchall()

        # filter by nearby locations if radius provided
        if radius:
            # default values are coordinates of Columbia University
            lat2 = float(latitude) if latitude else 40.807384
            lon2 = float(longitude) if longitude else -73.963036
            
            new_shops = []
            for row in shops:
                print(row)
                lat1 = float(row[3])
                lon1 = float(row[4])
                dist = haversine(lat1, lon1, lat2, lon2)

                if dist <= float(radius):
                    new_shops.append(row)
            shops = new_shops

        context = {}
        context['shops'] = shops
        
        return render_template('search.html', **context)
    elif request.method == 'GET':
        return render_template('search.html')


#
# upvote feature
#
@app.route('/upvote/<int:store_id>/<int:review_id>', methods=['POST'])
def upvote(store_id, review_id):
    query = f"""
                update customer_review
                set helpful_votes=helpful_votes + 1
                where review_id={review_id};
            """
    g.conn.execute(text(query))
    g.conn.commit()
    return redirect(f"/shop/{store_id}")


#
# delete review
#
@app.route('/delete_review/<int:store_id>/<int:review_id>', methods=['POST'])
def delete_review(store_id, review_id):
    customer_id = session.get('user_id')
    
    # ensure person deleting comment is the user logged in
    query = f"""
                select customer_id
                from review
                where review_id={review_id};
            """
    val = g.conn.execute(text(query)).fetchone()

    if not val or val[0] != customer_id:
        return redirect(f"/shop{store_id}")
    
    # delete from store_review
    query = f"""
                delete from store_review
                where review_id={review_id};
            """
    g.conn.execute(text(query))
    
    # delete frmo customer_review
    query = f"""
                delete from customer_review
                where review_id={review_id};
            """
    g.conn.execute(text(query))

    # delete from review table
    query = f"""
                delete from review
                where review_id={review_id};
            """
    g.conn.execute(text(query))
    g.conn.commit()

    return redirect(f"/shop/{store_id}")


#
# admin mode: add menu item
#
@app.route('/add_menu_item/<int:store_id>', methods=['POST'])
def add_menu_item(store_id):
    if not session.get('admin'):
        return redirect('/')
    
    # fetch id of last menu_id to generate next menu_id; since review_id not serial datatype
    query = f"""
                select max(menu_id)
                from menuitem;
            """
    cursor = g.conn.execute(text(query))
    last_menu_id = cursor.fetchone()[0]

    menu_id = last_menu_id + 1
    item_name = request.form.get('item_name')
    price = request.form.get('price')
    availability = request.form.get('availability')

    query = f"""
                insert into menuitem(menu_id, store_id, item_name, price, availability)
                values({menu_id}, {store_id}, '{item_name}', {price}, '{availability}')
            """
    g.conn.execute(text(query))

    query = f"""
                insert into has_menu(store_id, menu_id)
                values({store_id}, {menu_id})
            """
    g.conn.execute(text(query))

    g.conn.commit()
    return redirect(f"/shop/{store_id}")


#
# admin mode: add amenity
#
@app.route('/add_amenity/<int:store_id>', methods=['POST'])
def add_amenity(store_id):
    if not session.get('admin'):
        return redirect('/')
    
    # get form data
    existing_amenity_id = request.form.get('existing_amenity_id')
    new_amenity_name = request.form.get('new_amenity_name')
    new_amenity_description = request.form.get('new_amenity_description')

    # adding existing amenity
    if existing_amenity_id:
        query = f"""
                    insert into has_amenities(store_id, amenity_id)
                    values({store_id}, {existing_amenity_id});
                """
        g.conn.execute(text(query))
        g.conn.commit()
    elif new_amenity_name and new_amenity_description:
        # adding new amenity to db and store

        # fetch id of last amenity to generate next amenity_id; since amenity_id not serial datatype
        query = f"""
                    select max(amenity_id)
                    from amenity;
                """
        cursor = g.conn.execute(text(query))
        last_amenity_id = cursor.fetchone()[0]
        amenity_id = last_amenity_id + 1

        # add to amenities table
        query = f"""
                   insert into amenity(amenity_id, amenity_name, description)
                   values({amenity_id}, '{new_amenity_name}', '{new_amenity_description}');
                """
        g.conn.execute(text(query))

        # add to has_amenities table
        query = f"""
                    insert into has_amenities(store_id, amenity_id)
                    values({store_id}, {amenity_id});
                """
        g.conn.execute(text(query))
        g.conn.commit()

    return redirect(f"/shop/{store_id}")


#
# admin mode: toggle menu item availabiity
#
@app.route('/toggle_availability/<int:store_id>/<int:menu_id>', methods=['POST'])
def toggle_availability(store_id, menu_id):
    if not session.get('admin'):
        return redirect('/')

    availability = request.form.get('availability') == 'true'

    # update if a menu item is available or not
    query = f"""
                update menuitem
                set availability={availability}
                where menu_id={menu_id} and store_id={store_id};
            """
    g.conn.execute(text(query))
    g.conn.commit()

    return redirect(f"/shop/{store_id}")


#
# admin mode: toggle comment visiblity
#
@app.route('/toggle_visibility/<int:store_id>/<int:review_id>', methods=['POST'])
def toggle_visiblity(store_id, review_id):
    if not session.get('admin'):
        return redirect('/')

    visible_status = request.form.get('visible_status')

    # update comment visiblity
    query = f"""
                update store_review
                set visible_status='{visible_status}'
                where review_id={review_id} and store_id={store_id};
            """
    g.conn.execute(text(query))
    g.conn.commit()

    return redirect(f"/shop/{store_id}")


#
# shop detail page: information, reviews, amenities, and menu
# 
@app.route('/shop/<int:store_id>')
def view_shop(store_id):
    print(store_id)
    # fetch store details
    query = f"""
                select cs.store_id, store_name, email, phone, address, open_time, close_time, phone, avg(r.rating) as avg_rating
                from coffeeshop as cs
                left join review as r on cs.store_id=r.store_id
                where cs.store_id={store_id}
                group by cs.store_id, store_name, address, open_time, close_time, phone;
            """
    cursor = g.conn.execute(text(query))

    context = {}
    context["store_info"] = cursor.fetchone()

    # fetch customer reviews that are set visible by shop with total user upvotes
    # censorship options for admin
    if session.get('admin'):
        query = f"""
                select c.first_name, r.rating, r.comment, r.review_date, r.review_id, c.customer_id, cr.helpful_votes, sr.visible_status
                from review as r
                join customer as c on c.customer_id=r.customer_id
                join store_review as sr on r.review_id=sr.review_id
                join customer_review as cr on r.review_id=cr.review_id
                join coffeeshop as cs on cs.store_id=r.store_id
                where sr.store_id={store_id}
                order by cr.helpful_votes desc;
            """
    else:
        query = f"""
                    select c.first_name, r.rating, r.comment, r.review_date, r.review_id, c.customer_id, cr.helpful_votes
                    from review as r
                    join customer as c on c.customer_id=r.customer_id
                    join store_review as sr on r.review_id=sr.review_id
                    join customer_review as cr on r.review_id=cr.review_id
                    join coffeeshop as cs on cs.store_id=r.store_id
                    where sr.store_id={store_id} and sr.visible_status='visible'
                    order by cr.helpful_votes desc;
                """
    cursor = g.conn.execute(text(query))

    context["reviews"] = cursor.fetchall()

    # fetch menu items
    query = f"""
                select item_name, mi.menu_id, price, availability
                from menuitem as mi
                join has_menu as hm on mi.menu_id=hm.menu_id
                join coffeeshop as cs on cs.store_id=hm.store_id
                where cs.store_id={store_id};
            """

    cursor = g.conn.execute(text(query))
    context["menu_items"] = cursor.fetchall()
    context["store_id"] = store_id

    # fetch store amenities
    query = f"""
                select amenity_name, description
                from amenity as a
                join has_amenities as ha on a.amenity_id = ha.amenity_id
                join coffeeshop as cs on cs.store_id=ha.store_id
                where cs.store_id={store_id};
            """
        
    cursor = g.conn.execute(text(query))
    context["amenities"] = cursor.fetchall()

    # list of all amenities existing in db
    query = f"""
                select *
                from amenity
            """
    context["all_amenities"] = g.conn.execute(text(query)).fetchall()

    return render_template("shop.html", **context)


#
# function to submit customer review
#
@app.route('/add_review/<int:store_id>', methods=['GET', 'POST'])
def add_review(store_id):
    if request.method == 'POST':
        # fetch id of last review to generate next review_id; since review_id not serial datatype
        query = f"""
                    select max(review_id)
                    from review;
                """
        cursor = g.conn.execute(text(query))
        last_review_id = cursor.fetchone()[0]

        review_id = last_review_id + 1
        customer_id = session.get('user_id')
        store_id = store_id
        comment = request.form.get('comment')
        rating = int(request.form.get('rating'))

        # insert into review table
        query = f"""
                    insert into review(review_id, customer_id, store_id, comment, rating, review_date)
                    values({review_id}, {customer_id}, {store_id}, '{comment}', {rating}, CURRENT_DATE);
                """
        
        g.conn.execute(text(query))
        g.conn.commit()

        # insert into store_review table; meta information for shops about comment visiblity
        query = f"""
                    insert into store_review(review_id, store_id)
                    values({review_id}, {store_id});
                """
        g.conn.execute(text(query))
        g.conn.commit()

        # insert into customer_review table; meta information for users about upvotes
        query = f"""
                    insert into customer_review(customer_id, review_id)
                    values({customer_id}, {review_id});
                """
        g.conn.execute(text(query))
        g.conn.commit()

    return redirect(f"/shop/{store_id}")


#
# add customer visit
#
@app.route('/add_visit/<int:store_id>', methods=['POST'])
def add_visit(store_id):
    customer_id = session.get('user_id')

    # fetch id of last review to generate next review_id; since review_id not serial datatype
    query = f"""
                select max(visit_id)
                from visited;
            """
    cursor = g.conn.execute(text(query))
    last_visit_id = cursor.fetchone()[0]

    visit_id = last_visit_id + 1
    visit_date = request.form.get('visit_date')
    visit_time = request.form.get('visit_time')

    query = f"""
                insert into visited(visit_id, visit_date, visit_time, customer_id, store_id)
                values({visit_id}, '{visit_date}', '{visit_time}', {customer_id}, {store_id});
            """
    g.conn.execute(text(query))
    g.conn.commit()

    return redirect(f"/shop/{store_id}")


#
# info page for user
#
@app.route('/customer/<int:customer_id>')
def customer_detail(customer_id):
    # fetch user information
    query = f"""
                select *
                from customer as c
                where c.customer_id={customer_id};
            """
    cursor = g.conn.execute(text(query))
    user_info = cursor.fetchone()

    # fetch all store visits of customer
    query = f"""
                select v.visit_id, v.visit_date, v.visit_time, cs.store_name, cs.address
                from visited as v
                join coffeeshop as cs on v.store_id = cs.store_id
                where v.customer_id={customer_id};
            """
    
    cursor = g.conn.execute(text(query))
    visits = cursor.fetchall()

    # calculate total visits
    query = f"""
                select count(visit_id)
                from visited as v
                where v.customer_id={customer_id};
            """
    total_visits = g.conn.execute(text(query)).fetchone()[0]

    # calculate total reviews
    query = f"""
                select count(review_id)
                from customer_review as cr
                join customer as c on c.customer_id=cr.customer_id
                where c.customer_id={customer_id};
            """
    total_reviews = g.conn.execute(text(query)).fetchone()[0]

    # calculate coffee streak
    # a double reference to Visits table, all visits in a consecutive sequence or day streak generate same streak group
    query = f"""
            """
    streak = None
    # another table for # of visits to each shop they have been too

    context = {}
    context['user_info'] = user_info
    context['visits'] = visits
    context['total_reviews'] = total_reviews
    context['total_visits'] = total_visits
    context['streak'] = streak

    return render_template('customer.html', **context)


#
# login page for admins
#
@app.route('/admin_login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'GET':
        return render_template("admin_login.html")

    elif request.method == 'POST':
        email = request.form.get('email')

        if not email:
            print('please enter email')
            return render_template("error.html")
        
        # check if user in database, all emails are guarenteed to be unique
        query = f"""
                    select *
                    from customer as c
                    where c.email='{email}'
                """
        
        cursor = g.conn.execute(text(query))
        user = cursor.fetchone()

        if not user:
            context = {}
            context['desc'] = 'User/admin does not exist in database try again!'
            return render_template("admin_login.html", **context)

        # save user information in session
        session['user_id'] = user[0]
        session['user_name'] = user[2]
        session['user_email'] = user[1]
        session['admin'] = True
        
        print('ADMIN logged IN: ID, NAME, EMAIL', session['user_id'], session['user_name'], session['user_email'])

        print("going to home page")
        return redirect('/')
    
    return render_template("error.html")


#
# login page for users
#
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        print('now here haha')
        return render_template("login.html")

    elif request.method == 'POST':
        email = request.form.get('email')
        print("hahaha", email)

        if not email:
            print('please enter email')
            return render_template("error.html")
        
        # check if user in database, all emails are guarenteed to be unique
        query = f"""
                    select *
                    from customer as c
                    where c.email='{email}'
                """
        
        cursor = g.conn.execute(text(query))
        user = cursor.fetchone()

        if not user:
            context = {}
            context['desc'] = 'User does not exist in database try again!'

            return render_template("login.html", **context)

        # save user information in session
        session['user_id'] = user[0]
        session['user_name'] = user[2]
        session['user_email'] = user[1]
        session['admin'] = False
        
        print('person logged IN: ID, NAME, EMAIL', session['user_id'], session['user_name'], session['user_email'])

        print("going to home page")
        return redirect('/')
    
    return render_template("error.html")


#
# register page
#
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form.get('email')
        first_name = request.form.get('first_name')
        last_name = request.form.get('last_name')

        print(email, first_name, last_name)

        # check if email already exists
        query = f"""
                    select *
                    from customer as c
                    where c.email='{email}';
                """
        cursor = g.conn.execute(text(query))
        existing_user = cursor.fetchone()

        context= {}

        # if email/user exists already then ask to retry
        if existing_user:
            context['desc'] = 'email already exists in db, please try again!'
            return render_template('register.html', **context)

        # fetch id of last customer to generate next customer_id; since not serial datatype
        query = f"""
                    select max(customer_id)
                    from customer;
                """
        cursor = g.conn.execute(text(query))
        last_customer_id = cursor.fetchone()[0]

        customer_id = last_customer_id + 1

        # insert new user into customer table
        query = f"""
                    insert into customer(customer_id, email, first_name, last_name)
                    values({customer_id}, '{email}', '{first_name}', '{last_name}');
                """
        g.conn.execute(text(query))

        g.conn.commit()
        context['desc'] = 'registration complete please log in!'
        
        return render_template('register.html', **context)

    elif request.method == 'GET':
        return render_template('register.html')


#
# logout page
#
@app.route('/logout', methods=['GET'])
def logout():
    # clear the user information from the session object
    session.clear()
    session.modified = True

    return redirect('/login')


if __name__ == "__main__":
    # package for creating command line interfaces/tools
    import click

    # click based on function decorators
    @click.command()
    @click.option('--debug', is_flag=True)              # turn on debug mode
    @click.option('--threaded', is_flag=True)           # handle multiple requests concurrently
    @click.argument('HOST', default='0.0.0.0')
    @click.argument('PORT', default=8111, type=int)
    def run(debug, threaded, host, port):
        
        HOST, PORT = host, port
        print("running on %s:%d" % (HOST, PORT))
        app.run(host=HOST, port=PORT, debug=debug, threaded=threaded)

run()
